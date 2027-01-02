import io
import json
import logging
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx
from minio import Minio
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)

POLL_SECONDS = 30
IDLE_SECONDS = 60
MIN_REPLAY_SECONDS = 60
CAPTURE_TIMEOUT_SECONDS = 20
CHAT_ATTEMPTS = 5
CHAT_RETRY_SECONDS = 10
BUCKET = "enshora-media"


class Settings(BaseSettings):
    recordings_dir: Path = Path("/var/lib/mediamtx/recordings/media")
    live_api_url: str = "http://127.0.0.1:8000/api/live"
    media_hook_url: str = "http://127.0.0.1:8000/api/internal/media"
    media_api_url: str = "http://127.0.0.1:9997/v3"
    rtsp_url: str = "rtsp://127.0.0.1:8554"
    video_api_url: str = "https://enshora.kro.kr/api/video"
    minio_endpoint: str = "192.168.0.161:9000"
    minio_access_key: str
    minio_secret_key: str


def probe_duration(video: Path) -> float:
    probe = ["ffprobe", "-v", "error", "-show_entries", "format=duration"]
    return float(
        subprocess.check_output([*probe, "-of", "csv=p=0", str(video)], text=True)
    )


def first_keyframe(file: Path) -> float | None:
    """첫 키프레임의 위치. 브라우저 송출은 약 2초 뒤에야 나온다."""
    probe = ["ffprobe", "-v", "error", "-select_streams", "v:0"]
    entries = ["-show_entries", "packet=pts_time,flags", "-of", "csv=p=0"]
    packets = subprocess.check_output(
        [*probe, "-read_intervals", "%+20", *entries, str(file)], text=True
    )
    for packet in packets.splitlines():
        position, flags = packet.split(",")[:2]
        if "K" in flags:
            return float(position)
    return None


def merge(clips: list[tuple[Path, float]], video: Path, thumbnail: Path) -> float:
    """끊겨서 나뉜 녹화를 첫 키프레임부터 이어 붙이고 썸네일을 만든 뒤 영상 길이를 반환한다."""
    ffmpeg = ["ffmpeg", "-v", "error", "-y"]
    playlist = video.with_suffix(".txt")
    playlist.write_text(
        "".join(
            f"file '{file.as_posix()}'\ninpoint {skip:.6f}\n" for file, skip in clips
        )
    )
    source = ["-f", "concat", "-safe", "0", "-i", str(playlist)]
    encoding = ["-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart"]
    subprocess.run([*ffmpeg, *source, *encoding, str(video)], check=True)
    duration = probe_duration(video)
    # 시작과 끝의 어색한 장면을 피해 가운데 화면을 쓴다.
    middle = ["-ss", str(duration / 2), "-i", str(video)]
    subprocess.run([*ffmpeg, *middle, "-frames:v", "1", str(thumbnail)], check=True)
    return duration


def chat_offset(sent_at: float, parts: list[tuple[float, float]]) -> float | None:
    """채팅 시각을 이어 붙인 영상의 위치로 바꾼다. 영상이 끝난 뒤면 None이다."""
    position = 0.0
    for start, duration in parts:
        if sent_at < start + duration:
            # 송출 전이나 끊긴 동안의 채팅은 다음 조각의 시작에 둔다.
            return position + max(0.0, sent_at - start)
        position += duration
    return None


def save_chat(
    clips: list[tuple[Path, float]], key: str, settings: Settings, storage: Minio
) -> None:
    # 파일 이름은 mediamtx.yml의 recordPath 형식이다.
    parts = [
        (
            datetime.strptime(file.stem, "%Y-%m-%d_%H-%M-%S-%f_%z").timestamp() + skip,
            probe_duration(file) - skip,
        )
        for file, skip in clips
    ]
    url = f"{settings.live_api_url}/broadcasts/{key}/chat"
    chat, after_id = [], 0
    while (
        messages := httpx.get(url, params={"after_id": after_id})
        .raise_for_status()
        .json()
    ):
        after_id = messages[-1]["id"]
        for message in messages:
            sent_at = datetime.fromisoformat(message["sent_at"]).timestamp()
            offset = chat_offset(sent_at, parts)
            if offset is not None:
                chat.append(
                    {
                        "id": message["id"],
                        "login_id": message["login_id"],
                        "body": message["body"],
                        "offset_sec": round(offset, 1),
                    }
                )
    body = json.dumps(chat, ensure_ascii=False).encode()
    storage.put_object(
        BUCKET,
        f"replays/{key}.json",
        io.BytesIO(body),
        len(body),
        content_type="application/json",
    )


def try_save_chat(
    clips: list[tuple[Path, float]], key: str, settings: Settings, storage: Minio
) -> None:
    for attempt in range(1, CHAT_ATTEMPTS + 1):
        try:
            return save_chat(clips, key, settings, storage)
        except Exception:
            logger.exception("채팅 저장 실패 (%d/%d): %s", attempt, CHAT_ATTEMPTS, key)
        if attempt < CHAT_ATTEMPTS:
            time.sleep(CHAT_RETRY_SECONDS)
    logger.error("채팅 없이 다시보기를 등록합니다: %s", key)


def process(folder: Path, settings: Settings, storage: Minio) -> None:
    files = sorted(folder.glob("*.mp4"))
    if not files or time.time() - files[-1].stat().st_mtime < IDLE_SECONDS:
        return
    key = folder.name
    response = httpx.get(f"{settings.live_api_url}/broadcasts/{key}")
    broadcast = response.raise_for_status().json()
    if broadcast["ended_at"] is None:
        return
    if not broadcast["is_recording_enabled"]:
        # MediaMTX 재시작 직후 잠깐 녹화된 파일만 남아 있다.
        shutil.rmtree(folder)
        return

    # 중단돼도 합친 파일이 쌓이지 않도록 작업 폴더 하나를 비우고 다시 쓴다.
    work = settings.recordings_dir.parent / "work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    video, thumbnail = work / f"{key}.mp4", work / f"{key}.jpg"
    # 키프레임이 없는 짧은 조각은 재생할 수 없어 뺀다.
    clips = [
        (file, skip) for file in files if (skip := first_keyframe(file)) is not None
    ]
    duration = merge(clips, video, thumbnail) if clips else 0
    if duration >= MIN_REPLAY_SECONDS:
        try_save_chat(clips, key, settings, storage)
        for file, content_type in ((video, "video/mp4"), (thumbnail, "image/jpeg")):
            storage.fput_object(
                BUCKET, f"replays/{file.name}", str(file), content_type=content_type
            )
        asset = {
            "route_key": key,
            "asset_type": "replay",
            "title": broadcast["title"],
            "video_url": f"/media/replays/{video.name}",
            "thumbnail_url": f"/media/replays/{thumbnail.name}",
            "broadcast_id": broadcast["id"],
            "duration_sec": round(duration),
        }
        response = httpx.post(f"{settings.video_api_url}/assets", json=asset)
        if response.status_code != 409:  # 409는 이전 실행에서 이미 등록한 경우다.
            response.raise_for_status()
    shutil.rmtree(work)
    shutil.rmtree(folder)
    logger.info("녹화 처리 완료: %s (%.0f초)", key, duration)


def capture_frame(url: str) -> bytes:
    # 키프레임이 아닌 화면부터 받으면 그림이 깨질 수 있다.
    source = ["-skip_frame", "nokey", "-rtsp_transport", "tcp", "-i", url]
    # 영상을 지정하지 않으면 소리만 먼저 온 방송에서 기다리지 않고 실패한다.
    output = ["-map", "0:v:0", "-frames:v", "1"]
    output += ["-f", "image2pipe", "-c:v", "mjpeg", "-"]
    return subprocess.run(
        ["ffmpeg", "-v", "error", *source, *output],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        timeout=CAPTURE_TIMEOUT_SECONDS,
        check=True,
    ).stdout


def capture_thumbnail(path: str, settings: Settings, storage: Minio) -> None:
    """송출 화면을 썸네일로 저장한다. 직접 넣은 썸네일은 바꾸지 않는다."""
    key = path.removeprefix("media/")
    response = httpx.get(f"{settings.live_api_url}/broadcasts/{key}")
    broadcast = response.raise_for_status().json()
    current = broadcast["thumbnail_url"]
    if broadcast["ended_at"] or current not in (None, f"/media/replays/{key}.jpg"):
        return
    image = capture_frame(f"{settings.rtsp_url}/{path}")
    # 다시보기 썸네일과 이름이 같아 종료 후에는 다시보기 썸네일로 바뀐다.
    storage.put_object(
        BUCKET,
        f"replays/{key}.jpg",
        io.BytesIO(image),
        len(image),
        content_type="image/jpeg",
        metadata={"Cache-Control": "no-cache"},
    )
    if current is None:
        url = f"{settings.media_hook_url}/thumbnail"
        httpx.post(url, params={"route_key": key}).raise_for_status()


def capture_all(settings: Settings, storage: Minio) -> None:
    response = httpx.get(f"{settings.media_api_url}/paths/list")
    for path in response.raise_for_status().json()["items"]:
        if not path["ready"]:
            continue
        try:
            capture_thumbnail(path["name"], settings, storage)
        except Exception:
            logger.exception("썸네일 저장 실패, 다시 시도합니다: %s", path["name"])


def run_captures(settings: Settings, storage: Minio) -> None:
    while True:
        try:
            capture_all(settings, storage)
        except Exception:
            logger.exception("송출 목록 조회 실패")
        time.sleep(POLL_SECONDS)


def run() -> None:
    settings = Settings()
    storage = Minio(
        settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=False,
        region="us-east-1",
    )
    # 긴 방송을 합치는 동안에도 썸네일을 갱신한다.
    threading.Thread(target=run_captures, args=(settings, storage), daemon=True).start()
    while True:
        for folder in settings.recordings_dir.glob("*"):
            try:
                process(folder, settings, storage)
            except Exception:
                logger.exception("녹화 처리 실패, 다시 시도합니다: %s", folder.name)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    run()
