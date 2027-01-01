from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from video.db import page
from video.errors import AppError

from .schemas import AssetCreate, AssetType

SELECT_ASSET = """
    SELECT   va.*
           , va.asset_type AS broadcast_type
           , bc.title      AS broadcast_title
           , bc.route_key AS broadcast_key
           , bc.category_id
           , bc.started_at
           , bc.ended_at
           , (SELECT COUNT(*) FROM video_like_users WHERE asset_id = va.id) AS like_count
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
    q: str | None,
    shuffle: bool = False,
    live_first_limit: int = 3,
) -> dict:
    sql = (
        SELECT_ASSET
        + PUBLISHED
        + """
    AND      (:category_id IS NULL OR bc.category_id = :category_id)
    AND      (:pattern IS NULL OR va.title LIKE :pattern OR va.video_title LIKE :pattern)
    """
    )
    params = {
        "kind": kind,
        "category_id": category_id,
        "pattern": f"%{q.strip()}%" if q else None,
    }
    if not shuffle:
        sql += """
    AND      (:cursor = 0 OR va.id < :cursor)
    ORDER BY va.id DESC
    LIMIT    :size
    """
        params.update(cursor=after_id, size=limit + 1)
        items = [dict(row) for row in conn.execute(text(sql), params).mappings()]
        return page(items, limit)

    items = []
    if after_id == 0 and live_first_limit > 0:
        live_sql = (
            sql
            + """
    AND      bc.broadcast_type = 'live'
    ORDER BY bc.started_at DESC, va.id DESC
    LIMIT    :size
    """
        )
        params["size"] = min(live_first_limit, limit)
        items = [dict(row) for row in conn.execute(text(live_sql), params).mappings()]

    if len(items) < limit:
        rand_fn = "RANDOM()" if conn.dialect.name == "sqlite" else "RAND()"
        random_sql = (
            sql
            + f"""
    AND      (bc.broadcast_type IS NULL OR bc.broadcast_type <> 'live')
    ORDER BY {rand_fn}
    LIMIT    :size
    """
        )
        params["size"] = limit - len(items)
        rows = conn.execute(text(random_sql), params).mappings()
        items.extend(dict(row) for row in rows)

    # 무작위 조회에서는 영상 ID 대신 페이지 번호를 커서로 사용합니다.
    return {
        "items": items,
        "next_after_id": after_id + 1 if len(items) >= limit else None,
    }


def _one(conn: Connection, sql: str, params: dict) -> dict:
    row = conn.execute(text(SELECT_ASSET + sql), params).mappings().first()
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return dict(row)


def detail(conn: Connection, kind: AssetType, route_key: str) -> dict:
    sql = PUBLISHED + "    AND      va.route_key  = :key"
    return _one(conn, sql, {"kind": kind, "key": route_key})


def increment_view_count(conn: Connection, kind: AssetType, route_key: str) -> dict:
    where = """
    WHERE    asset_type = :kind
    AND      status     = 'published'
    AND      route_key  = :key
    """
    update = """
    UPDATE   video_assets
    SET      view_count = view_count + 1
    """
    select = """
    SELECT   view_count
    FROM     video_assets
    """
    params = {"kind": kind, "key": route_key}
    with conn.begin():
        result = conn.execute(text(update + where), params)
        if result.rowcount == 0:
            raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
        row = conn.execute(text(select + where), params).mappings().one()
        return dict(row)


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


def is_liked(conn: Connection, asset_id: int, user_id: int | None) -> bool:
    sql = "SELECT 1 FROM video_like_users WHERE asset_id = :id AND user_id = :user"
    return bool(conn.scalar(text(sql), {"id": asset_id, "user": user_id}))


def likes(
    conn: Connection, kind: AssetType, route_key: str, user_id: int | None
) -> dict:
    asset = detail(conn, kind, route_key)
    return {
        "like_count": asset["like_count"],
        "is_liked": is_liked(conn, asset["id"], user_id),
    }


def toggle_like(
    conn: Connection, kind: AssetType, route_key: str, user_id: int
) -> dict:
    with conn.begin():
        if conn.dialect.name != "sqlite":
            conn.execute(
                text("SELECT id FROM video_assets WHERE route_key = :key FOR UPDATE"),
                {"key": route_key},
            )
        asset = detail(conn, kind, route_key)
        if kind == "replay" and asset["broadcast_id"] and not asset["ended_at"]:
            raise AppError(409, "BROADCAST_NOT_ENDED", "방송 종료 후 눌러 주세요.")

        liked = not is_liked(conn, asset["id"], user_id)
        conn.execute(
            text("""
                REPLACE INTO video_likes (asset_id, user_id, is_liked)
                VALUES (:id, :user, :liked)
            """),
            {"id": asset["id"], "user": user_id, "liked": liked},
        )
        return {
            "is_liked": liked,
            "like_count": asset["like_count"] + (1 if liked else -1),
        }
