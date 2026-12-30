from uuid import uuid4

from sqlalchemy import Connection, bindparam, text

from live.db import page
from live.errors import AppError

from .schemas import BroadcastCreate

SELECT_BROADCAST = """
    SELECT   b.*
           , c.code          AS category
    FROM     broadcasts b
    JOIN     category_catalog c
    ON       c.id  = b.category_id
"""


def broadcasts(
    conn: Connection,
    kind: str | None = None,
    category: str | None = None,
    featured: bool | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    sql = (
        SELECT_BROADCAST
        + """
            WHERE    (:kind IS NULL OR b.broadcast_type = :kind)
            AND      (:category IS NULL OR c.code = :category)
            AND      (:featured IS NULL OR b.is_featured = :featured)
            ORDER BY b.view_count DESC
                   , b.id
        """
    )
    if limit is not None:
        sql += """
            LIMIT    :size
            OFFSET   :offset
        """
    params = {
        "kind": kind,
        "category": None if category == "all" else category,
        "featured": featured,
        "size": limit,
        "offset": offset,
    }
    items = [dict(row) for row in conn.execute(text(sql), params).mappings()]
    attach_tags(conn, items)
    attach_products(conn, items, False)
    return items


def attach_tags(conn: Connection, items: list[dict]) -> None:
    by_id = {item["id"]: item for item in items}
    for item in items:
        item["tags"] = []
    sql = """
        SELECT   broadcast_id
               , tag_name
        FROM     broadcast_tags
        WHERE    broadcast_id IN :ids
        ORDER BY display_order
               , id
    """
    for tag in conn.execute(
        text(sql).bindparams(bindparam("ids", expanding=True)), {"ids": list(by_id)}
    ).mappings():
        by_id[tag["broadcast_id"]]["tags"].append(tag["tag_name"])


def attach_products(conn: Connection, items: list[dict], include_all: bool) -> None:
    by_id = {item["id"]: item for item in items}
    for item in items:
        item["representative_product"] = None
        item["products"] = []
    sql = """
        SELECT   bp.broadcast_id
               , bp.display_order
               , p.*
        FROM     broadcast_products bp
        JOIN     product_catalog p
        ON       p.id            = bp.product_id
        WHERE    bp.broadcast_id IN :ids
        AND      p.is_deleted     = 0
        AND      (:include_all OR bp.display_order = 0)
        ORDER BY bp.display_order
    """
    for product in conn.execute(
        text(sql).bindparams(bindparam("ids", expanding=True)),
        {"ids": list(by_id), "include_all": include_all},
    ).mappings():
        item = by_id[product["broadcast_id"]]
        item["products"].append(product)
        if product["display_order"] == 0:
            item["representative_product"] = product


def detail(conn: Connection, route_key: str) -> dict:
    row = (
        conn.execute(
            text(SELECT_BROADCAST + "    WHERE    b.route_key = :key"),
            {"key": route_key},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    item = dict(row)
    attach_tags(conn, [item])
    attach_products(conn, [item], True)
    item["like_count"] = like_count(conn, item["id"])
    return item


def broadcast_id(conn: Connection, route_key: str, live_only: bool = False) -> int:
    sql = """
        SELECT   id
        FROM     broadcasts
        WHERE    route_key = :key
        AND      (:live_only = 0 OR broadcast_type = 'live')
        """
    item_id = conn.execute(
        text(sql), {"key": route_key, "live_only": live_only}
    ).scalar()
    if item_id is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return item_id


def like_count(conn: Connection, item_id: int) -> int:
    return int(
        conn.execute(
            text("""
                SELECT   COUNT(*)
                FROM     broadcast_likes
                WHERE    broadcast_id = :id
            """),
            {"id": item_id},
        ).scalar()
    )


def likes(conn: Connection, route_key: str, user_id: int | None) -> dict:
    item_id = broadcast_id(conn, route_key)
    row = conn.execute(
        text("""
            SELECT   id
            FROM     broadcast_likes
            WHERE    broadcast_id = :id
            AND      user_id      = :user
        """),
        {"id": item_id, "user": user_id},
    ).first()
    return {"is_liked": row is not None, "like_count": like_count(conn, item_id)}


def toggle_like(conn: Connection, route_key: str, user_id: int) -> dict:
    item_id = broadcast_id(conn, route_key)
    params = {"id": item_id, "user": user_id}
    # 등록부터 시도해 행을 잠그고, 이미 누른 행(2 이상)이면 취소로 지운다.
    # 삭제나 INSERT IGNORE를 먼저 하면 동시 요청끼리 교착된다.
    conn.execute(
        text("""
            INSERT INTO broadcast_likes (broadcast_id
                                       , user_id
                                        )
            VALUES      (:id
                       , :user
                        )
            ON DUPLICATE KEY UPDATE tap_count = tap_count + 1
        """),
        params,
    )
    deleted = conn.execute(
        text("""
            DELETE FROM broadcast_likes
            WHERE       broadcast_id = :id
            AND         user_id      = :user
            AND         tap_count    > 1
        """),
        params,
    ).rowcount
    return {"is_liked": not deleted, "like_count": like_count(conn, item_id)}


def search(conn: Connection, q: str, after_id: int, limit: int) -> dict:
    sql = """
        SELECT   id
               , route_key                    AS broadcast_key
               , title                        AS broadcast_title
               , COALESCE(video_title, title) AS video_title
               , broadcast_type               AS playback_type
        FROM     broadcasts
        WHERE    broadcast_type IN ('live', 'replay')
        AND      id             > :cursor
        AND      (title LIKE :pattern OR video_title LIKE :pattern)
        ORDER BY id
        LIMIT    :size
        """
    params = {"cursor": after_id, "pattern": f"%{q.strip()}%", "size": limit + 1}
    items = [dict(row) for row in conn.execute(text(sql), params).mappings()]
    return page(items, limit)


def options(conn: Connection) -> dict:
    categories = conn.execute(
        text("SELECT id, code AS name FROM category_catalog ORDER BY code, id")
    )
    return {
        "categories": [dict(row) for row in categories.mappings()],
    }


def create(conn: Connection, payload: BroadcastCreate) -> dict:
    exists = conn.execute(
        text("SELECT 1 FROM category_catalog WHERE id = :category_id"),
        payload.model_dump(),
    ).scalar()
    if not exists:
        raise AppError(409, "DATA_CONFLICT", "카테고리를 확인해 주세요.")
    route_key = uuid4().hex
    conn.execute(
        text("""
            INSERT INTO broadcasts (route_key
                                  , category_id
                                  , broadcast_type
                                  , title
                                   )
            VALUES      (:route_key
                       , :category_id
                       , 'live'
                       , :title
                        )
        """),
        payload.model_dump() | {"route_key": route_key},
    )
    return detail(conn, route_key)
