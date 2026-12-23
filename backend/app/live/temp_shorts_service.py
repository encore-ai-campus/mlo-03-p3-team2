from pathlib import Path
from urllib.parse import quote

from app.live.schemas import TempShortItem
from app.live.temp_shorts_repository import read_manifest

VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}
THUMBNAIL_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _media_url(base_url: str, value: object, extensions: set[str]) -> str | None:
    if not isinstance(value, str):
        return None
    filename = value.removeprefix("shorts/")
    if any(part in filename for part in ("/", "\\", "..", ":", "\0")):
        return None
    if Path(filename).suffix.lower() not in extensions:
        return None
    return f"{base_url.rstrip('/')}/{quote(filename, safe='')}"


def list_shorts(manifest_path: Path | None, media_base_url: str) -> list[TempShortItem]:
    shorts = []
    for index, item in enumerate(read_manifest(manifest_path), start=1):
        video = item.get("video_file") or item.get("short_file") or item.get("file")
        video_url = _media_url(media_base_url, video, VIDEO_EXTENSIONS)
        if video_url is None:
            continue
        item_id = item.get("id")
        if item_id is None:
            item_id = item.get("pixabay_id")
        shorts.append(
            TempShortItem(
                id=str(item_id if item_id is not None else index),
                video_url=video_url,
                thumbnail_url=_media_url(
                    media_base_url, item.get("thumbnail_file"), THUMBNAIL_EXTENSIONS
                ),
            )
        )
    return shorts
