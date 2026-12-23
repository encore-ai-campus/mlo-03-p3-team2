import random
from pathlib import Path
from urllib.parse import quote

from app.live.schemas import TempShortItem
from app.live.temp_shorts_repository import read_manifest

VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}
THUMBNAIL_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_TAGS = 8
DESCRIPTION_TAG_COUNT = 4


def _media_url(base_url: str, value: object, extensions: set[str]) -> str | None:
    if not isinstance(value, str):
        return None
    filename = value.removeprefix("shorts/")
    if any(part in filename for part in ("/", "\\", "..", ":", "\0")):
        return None
    if Path(filename).suffix.lower() not in extensions:
        return None
    return f"{base_url.rstrip('/')}/{quote(filename, safe='')}"


def _clean_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _non_negative_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    rounded = round(value)
    return rounded if rounded >= 0 else None


def _duration_sec(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value <= 0:
        return None
    return max(1, round(value))


def _parse_tags(value: object) -> list[str]:
    if isinstance(value, str):
        raw_tags: list[object] = list(value.split(","))
    elif isinstance(value, list):
        raw_tags = value
    else:
        return []

    seen: set[str] = set()
    tags: list[str] = []
    for raw in raw_tags:
        tag = _clean_text(raw)
        if tag is None or tag in seen:
            continue
        seen.add(tag)
        tags.append(tag)
        if len(tags) >= MAX_TAGS:
            break
    return tags


def _build_title(item: dict[str, object], category: str | None) -> str | None:
    explicit = _clean_text(item.get("title"))
    if explicit is not None:
        return explicit
    query = _clean_text(item.get("query"))
    if category and query:
        return f"{category} · {query}"
    return category or query


def _build_description(item: dict[str, object], tags: list[str]) -> str | None:
    explicit = _clean_text(item.get("description"))
    if explicit is not None:
        return explicit
    if not tags:
        return None
    return " ".join(f"#{tag}" for tag in tags[:DESCRIPTION_TAG_COUNT])


def list_shorts(
    manifest_path: Path | None,
    media_base_url: str,
    *,
    shuffle: bool = False,
    limit: int | None = None,
) -> list[TempShortItem]:
    shorts = []
    for index, item in enumerate(read_manifest(manifest_path), start=1):
        video = item.get("video_file") or item.get("short_file") or item.get("file")
        video_url = _media_url(media_base_url, video, VIDEO_EXTENSIONS)
        if video_url is None:
            continue
        item_id = item.get("id")
        if item_id is None:
            item_id = item.get("pixabay_id")
        category = _clean_text(item.get("category_ko")) or _clean_text(
            item.get("category")
        )
        tags = _parse_tags(item.get("tags"))
        shorts.append(
            TempShortItem(
                id=str(item_id if item_id is not None else index),
                video_url=video_url,
                thumbnail_url=_media_url(
                    media_base_url, item.get("thumbnail_file"), THUMBNAIL_EXTENSIONS
                ),
                title=_build_title(item, category),
                description=_build_description(item, tags),
                category=category,
                channel_name=_clean_text(item.get("channel_name"))
                or _clean_text(item.get("user")),
                duration_sec=_duration_sec(item.get("duration_sec")),
                views=_non_negative_int(item.get("views")),
                likes=_non_negative_int(item.get("likes")),
                tags=tags,
                notice=_clean_text(item.get("notice")),
                product_name=_clean_text(item.get("product_name")),
                product_price=_non_negative_int(item.get("product_price")),
                product_stock=_non_negative_int(item.get("product_stock")),
                product_emoji=_clean_text(item.get("product_emoji")),
            )
        )
    if shuffle:
        if limit is not None:
            return random.sample(shorts, min(limit, len(shorts)))
        random.shuffle(shorts)
        return shorts
    if limit is not None:
        return shorts[:limit]
    return shorts
