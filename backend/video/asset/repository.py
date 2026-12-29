from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from video.db import page
from video.errors import AppError

from .schemas import AssetCreate, AssetType

SELECT_ASSET = """
    SELECT   va.*
           , va.asset_type AS broadcast_type
           , bc.title      AS broadcast_title
           , bc.route_key AS broadcast_route_key
           , bc.channel_id
           , bc.category_id
           , bc.started_at
           , bc.ended_at
    FROM     video_assets va
    LEFT JOIN broadcast_catalog bc
    ON       bc.broadcast_id = va.broadcast_id
    AND      bc.is_deleted   = 0
"""

PUBLISHED = """
    WHERE    va.asset_type = :kind
    AND      va.status     = 'published'
"""


def assets(
    conn: Connection,
    kind: AssetType,
    after_id: int,
    limit: int,
    category_id: int | None,
    channel_id: int | None,
    q: str | None,
) -> dict:
    sql = (
        SELECT_ASSET
        + PUBLISHED
        + """
    AND      va.id         > :cursor
    AND      (:category_id IS NULL OR bc.category_id = :category_id)
    AND      (:channel_id  IS NULL OR bc.channel_id  = :channel_id)
    AND      (:pattern IS NULL OR va.title LIKE :pattern OR va.video_title LIKE :pattern)
    ORDER BY va.id
    LIMIT    :size
    """
    )
    params = {
        "kind": kind,
        "cursor": after_id,
        "category_id": category_id,
        "channel_id": channel_id,
        "pattern": f"%{q.strip()}%" if q else None,
        "size": limit + 1,
    }
    items = [dict(row) for row in conn.execute(text(sql), params).mappings()]
    return page(items, limit)


def _one(conn: Connection, sql: str, params: dict) -> dict:
    row = conn.execute(text(SELECT_ASSET + sql), params).mappings().first()
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return dict(row)


def detail(conn: Connection, kind: AssetType, route_key: str) -> dict:
    sql = PUBLISHED + "    AND      va.route_key  = :key"
    return _one(conn, sql, {"kind": kind, "key": route_key})


def by_id(conn: Connection, asset_id: int) -> dict:
    sql = """
    WHERE    va.id     = :id
    AND      va.status <> 'deleted'
    """
    return _one(conn, sql, {"id": asset_id})


def create(conn: Connection, asset: AssetCreate) -> dict:
    sql = """
    INSERT INTO video_assets
           (route_key, asset_type, title, video_url, broadcast_id, status
          , description, video_title, thumbnail_url, duration_sec)
    VALUES (:route_key, :asset_type, :title, :video_url, :broadcast_id, :status
          , :description, :video_title, :thumbnail_url, :duration_sec)
    """
    try:
        with conn.begin():
            result = conn.execute(text(sql), asset.model_dump())
            return _one(conn, "    WHERE    va.id = :id", {"id": result.lastrowid})
    except IntegrityError as exc:
        if exc.orig.args[
            0
        ] == 1062 or "UNIQUE constraint failed: video_assets.route_key" in str(
            exc.orig
        ):
            raise AppError(
                409, "DUPLICATE_ROUTE_KEY", "이미 사용 중인 영상 경로입니다."
            ) from exc
        raise
