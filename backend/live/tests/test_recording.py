import json
import os
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest

from live.recording import uploader


@pytest.fixture
def recording(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """종료된 2분짜리 방송. 각 테스트에서 필요한 값만 바꾼다."""
    fake = MagicMock(ended_at="2026-12-29T09:00:00Z", duration=120.4, status=201)
    fake.is_recording_enabled = True
    fake.folder = tmp_path / "media" / "abc"
    fake.folder.mkdir(parents=True)
    fake.names = [
        "2026-12-29_17-00-00-000000_+0900.mp4",
        "2026-12-29_17-02-00-000000_+0900.mp4",
    ]
    for name in reversed(fake.names):
        (fake.folder / name).touch()
        os.utime(fake.folder / name, (0, 0))

    def merge(clips: list[tuple[Path, float]], video: Path, thumbnail: Path) -> float:
        fake.merged = [file.name for file, _ in clips]
        return fake.duration

    fake.chat = []
    fake.chat_failures = 0

    def get(url: str, params: dict | None = None) -> httpx.Response:
        body, status = {"id": 7, "title": "방송", "ended_at": fake.ended_at}, 200
        body["is_recording_enabled"] = fake.is_recording_enabled
        if params is not None:
            assert url.endswith("/broadcasts/abc/chat")
            # 두 개씩 나눠 받아 이어서 조회하는지 확인한다.
            body = [row for row in fake.chat if row["id"] > params["after_id"]][:2]
            if fake.chat_failures:
                fake.chat_failures -= 1
                status = 503
        return httpx.Response(status, json=body, request=httpx.Request("GET", url))

    def post(url: str, json: dict) -> httpx.Response:
        fake.asset = json
        return httpx.Response(fake.status, request=httpx.Request("POST", url))

    fake.keyframes = dict.fromkeys(fake.names, 0.0)
    monkeypatch.setattr(uploader, "merge", merge)
    monkeypatch.setattr(
        uploader, "first_keyframe", lambda file: fake.keyframes[file.name]
    )
    monkeypatch.setattr(uploader, "probe_duration", lambda video: 60.0)
    monkeypatch.setattr(uploader.time, "sleep", fake.sleep)
    monkeypatch.setattr(uploader.httpx, "get", get)
    monkeypatch.setattr(uploader.httpx, "post", post)
    settings = uploader.Settings(
        recordings_dir=fake.folder.parent, minio_access_key="", minio_secret_key=""
    )
    fake.process = lambda: uploader.process(fake.folder, settings, fake.storage)
    fake.uploaded = fake.storage.fput_object
    return fake


@pytest.mark.parametrize("status", [201, 409])
def test_registers_ended_broadcast(recording: MagicMock, status: int) -> None:
    recording.status = status
    recording.process()
    assert recording.merged == recording.names
    assert [call.args[1] for call in recording.uploaded.call_args_list] == [
        "replays/abc.mp4",
        "replays/abc.jpg",
    ]
    assert recording.asset == {
        "route_key": "abc",
        "asset_type": "replay",
        "title": "방송",
        "video_url": "/media/replays/abc.mp4",
        "thumbnail_url": "/media/replays/abc.jpg",
        "broadcast_id": 7,
        "duration_sec": 120,
    }
    assert not recording.folder.exists()


@pytest.mark.parametrize(
    ("thumbnail_url", "ended_at", "uploads", "saves"),
    [
        (None, None, 1, 1),
        ("/media/replays/abc.jpg", None, 1, 0),
        ("https://example.com/cover.jpg", None, 0, 0),
        (None, "2026-12-29T09:00:00Z", 0, 0),
    ],
)
def test_captures_thumbnail(
    monkeypatch: pytest.MonkeyPatch,
    thumbnail_url: str | None,
    ended_at: str | None,
    uploads: int,
    saves: int,
) -> None:
    http, storage = MagicMock(), MagicMock()
    paths = [
        {"name": "media/off", "ready": False},
        {"name": "media/abc", "ready": True},
    ]
    broadcast = {"thumbnail_url": thumbnail_url, "ended_at": ended_at}
    http.get.return_value.raise_for_status.return_value.json.side_effect = [
        {"items": paths},
        broadcast,
    ]
    monkeypatch.setattr(uploader, "httpx", http)
    monkeypatch.setattr(uploader, "capture_frame", lambda url: b"jpg")
    settings = uploader.Settings(minio_access_key="", minio_secret_key="")
    uploader.capture_all(settings, storage)
    assert storage.put_object.call_count == uploads
    assert http.post.call_count == saves
    if uploads:
        assert storage.put_object.call_args.args[1] == "replays/abc.jpg"


def test_capture_waits_for_video(monkeypatch: pytest.MonkeyPatch) -> None:
    run = MagicMock()
    monkeypatch.setattr(uploader.subprocess, "run", run)
    uploader.capture_frame("rtsp://test")
    command = run.call_args.args[0]
    assert command[command.index("-map") + 1] == "0:v:0"


def test_capture_failure_does_not_stop_others(monkeypatch: pytest.MonkeyPatch) -> None:
    http, capture = MagicMock(), MagicMock(side_effect=[OSError, None])
    http.get.return_value.raise_for_status.return_value.json.return_value = {
        "items": [{"name": name, "ready": True} for name in ("media/a", "media/b")]
    }
    monkeypatch.setattr(uploader, "httpx", http)
    monkeypatch.setattr(uploader, "capture_thumbnail", capture)
    uploader.capture_all(MagicMock(), MagicMock())
    assert capture.call_count == 2


def test_waits_until_broadcast_ends(recording: MagicMock) -> None:
    recording.ended_at = None
    recording.process()
    recording.uploaded.assert_not_called()
    assert recording.folder.exists()


def test_waits_until_recording_is_idle(recording: MagicMock) -> None:
    (recording.folder / "3.mp4").touch()
    recording.process()
    recording.uploaded.assert_not_called()
    assert recording.folder.exists()


def test_discards_broadcast_without_recording(recording: MagicMock) -> None:
    recording.is_recording_enabled = False
    recording.process()
    recording.uploaded.assert_not_called()
    assert not recording.folder.exists()


def test_discards_short_broadcast(recording: MagicMock) -> None:
    recording.duration = 59.0
    recording.process()
    recording.uploaded.assert_not_called()
    assert not recording.folder.exists()


def test_keeps_recording_when_upload_or_register_fails(recording: MagicMock) -> None:
    recording.uploaded.side_effect = OSError
    with pytest.raises(OSError):
        recording.process()
    recording.uploaded.side_effect = None
    recording.status = 503
    with pytest.raises(httpx.HTTPStatusError):
        recording.process()
    assert recording.folder.exists()
    recording.status = 201
    recording.process()
    assert not recording.folder.exists()


def saved_chat(recording: MagicMock) -> list[tuple[int, float]]:
    call = recording.storage.put_object.call_args
    assert call.args[1] == "replays/abc.json"
    return [(row["id"], row["offset_sec"]) for row in json.load(call.args[2])]


def test_saves_chat_at_replay_position(recording: MagicMock) -> None:
    # 08:00:00Z부터 60초, 60초 끊긴 뒤 08:02:00Z부터 60초를 녹화했다.
    times = ["07:59:50", "08:00:30", "08:01:30", "08:02:15", "08:03:00"]
    recording.chat = [
        {
            "id": number,
            "broadcast_id": 7,
            "login_id": "reader",
            "body": "안녕",
            "sent_at": f"2026-12-29T{sent_at}Z",
        }
        for number, sent_at in enumerate(times, 1)
    ]
    recording.process()
    assert saved_chat(recording) == [(1, 0.0), (2, 30.0), (3, 60.0), (4, 75.0)]
    recording.sleep.assert_not_called()


@pytest.mark.parametrize(("failures", "waits"), [(4, 4), (5, 4)])
def test_retries_chat_then_registers(
    recording: MagicMock, failures: int, waits: int
) -> None:
    recording.chat_failures = failures
    recording.process()
    assert recording.sleep.call_count == waits
    assert recording.storage.put_object.called == (failures < 5)
    assert recording.asset["route_key"] == "abc"
    assert not recording.folder.exists()


def test_moves_chat_by_trimmed_seconds(recording: MagicMock) -> None:
    # 두 조각 모두 첫 키프레임까지 2초를 잘라 58초씩 이어 붙인다.
    recording.keyframes = dict.fromkeys(recording.names, 2.0)
    times = ["08:00:01", "08:00:30", "08:02:01", "08:02:15"]
    recording.chat = [
        {
            "id": number,
            "login_id": "reader",
            "body": "안녕",
            "sent_at": f"2026-12-29T{sent_at}Z",
        }
        for number, sent_at in enumerate(times, 1)
    ]
    recording.process()
    assert saved_chat(recording) == [(1, 0.0), (2, 28.0), (3, 58.0), (4, 71.0)]


def test_skips_clip_without_keyframe(recording: MagicMock) -> None:
    recording.keyframes[recording.names[0]] = None
    recording.process()
    assert recording.merged == recording.names[1:]


def test_discards_recording_without_keyframe(recording: MagicMock) -> None:
    recording.keyframes = dict.fromkeys(recording.names)
    recording.process()
    recording.uploaded.assert_not_called()
    assert not recording.folder.exists()
