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
    fake.folder = tmp_path / "media" / "abc"
    fake.folder.mkdir(parents=True)
    for name in ("2.mp4", "1.mp4"):
        (fake.folder / name).touch()
        os.utime(fake.folder / name, (0, 0))

    def merge(files: list[Path], video: Path, thumbnail: Path) -> float:
        fake.merged = [file.name for file in files]
        return fake.duration

    def get(url: str) -> httpx.Response:
        body = {"id": 7, "title": "방송", "ended_at": fake.ended_at}
        return httpx.Response(200, json=body, request=httpx.Request("GET", url))

    def post(url: str, json: dict) -> httpx.Response:
        fake.asset = json
        return httpx.Response(fake.status, request=httpx.Request("POST", url))

    monkeypatch.setattr(uploader, "merge", merge)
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
    assert recording.merged == ["1.mp4", "2.mp4"]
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
