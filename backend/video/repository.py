import json
import random
from collections.abc import Mapping
from typing import Any

from sqlalchemy import Connection, text

from video.schemas import ReplayItem, ShortItem

REPLAY_SELECT = (
    "SELECT v.id, v.broadcast_id, b.broadcast_key, b.title AS broadcast_title, "
    "v.title, v.playback_type, v.status, v.playback_ref AS video_url, "
    "v.thumbnail_url, v.published_at, v.duration_ms, v.created_at, v.updated_at "
    "FROM live_videos AS v "
    "JOIN broadcast_catalog AS b ON b.id = v.broadcast_id"
)

SHORT_SELECT = (
    "SELECT id, short_key, video_url, thumbnail_url, title, description, "
    "category, channel_name, duration_sec, views, likes, tags_json, notice, "
    "product_name, product_price, product_stock, product_emoji, status, "
    "published_at, created_at, updated_at "
    "FROM short_videos"
)


def _to_short(row: Mapping[str, Any]) -> ShortItem:
    data = dict(row)
    raw_tags = data.pop("tags_json", None)
    data["tags"] = json.loads(raw_tags) if raw_tags else []
    return ShortItem.model_validate(data)


def list_replays(
    conn: Connection,
    *,
    limit: int = 20,
    offset: int = 0,
    broadcast_id: int | None = None,
    status: str | None = None,
) -> list[ReplayItem]:
    where = ["v.playback_type IN ('replay', 'recorded')"]
    params: dict[str, Any] = {"limit": limit, "offset": offset}
    if broadcast_id is not None:
        where.append("v.broadcast_id = :broadcast_id")
        params["broadcast_id"] = broadcast_id
    if status is not None:
        where.append("v.status = :status")
        params["status"] = status

    sql = f"{REPLAY_SELECT} WHERE {' AND '.join(where)} ORDER BY v.id LIMIT :limit OFFSET :offset"
    rows = conn.execute(text(sql), params).mappings()
    return [ReplayItem.model_validate(row) for row in rows]


def get_replay(conn: Connection, video_id: int) -> ReplayItem | None:
    row = (
        conn.execute(
            text(
                f"{REPLAY_SELECT} "
                "WHERE v.id = :video_id AND v.playback_type IN ('replay', 'recorded')"
            ),
            {"video_id": video_id},
        )
        .mappings()
        .one_or_none()
    )
    return ReplayItem.model_validate(row) if row is not None else None


def list_shorts(
    conn: Connection,
    *,
    limit: int = 20,
    offset: int = 0,
    category: str | None = None,
    shuffle: bool = False,
    status: str | None = None,
) -> list[ShortItem]:
    where: list[str] = []
    params: dict[str, Any] = {"limit": limit, "offset": offset}
    if category is not None:
        where.append("category = :category")
        params["category"] = category
    if status is not None:
        where.append("status = :status")
        params["status"] = status

    where_sql = f" WHERE {' AND '.join(where)}" if where else ""
    if shuffle:
        rows = conn.execute(text(f"{SHORT_SELECT}{where_sql}"), params).mappings()
        items = [_to_short(row) for row in rows]
        random.shuffle(items)
        return items[:limit]

    sql = f"{SHORT_SELECT}{where_sql} ORDER BY id LIMIT :limit OFFSET :offset"
    rows = conn.execute(text(sql), params).mappings()
    return [_to_short(row) for row in rows]


def get_short(conn: Connection, short_id: int) -> ShortItem | None:
    row = (
        conn.execute(
            text(f"{SHORT_SELECT} WHERE id = :short_id"),
            {"short_id": short_id},
        )
        .mappings()
        .one_or_none()
    )
    return _to_short(row) if row is not None else None
