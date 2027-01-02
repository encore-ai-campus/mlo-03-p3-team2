from datetime import UTC, date, datetime, time, timedelta, timezone
from uuid import uuid4

from sqlalchemy import Connection, bindparam, text

from live.db import page
from live.errors import AppError
from live.studio.repository import lock_broadcast

from .schemas import BroadcastCreate

KST = timezone(timedelta(hours=9))
REWATCH_AFTER = timedelta(minutes=5)
# 상시 반복 라이브는 시청 기록과 방송 조회에서 제외한다.
LOOPS = "/media/live-loops/%"

BROADCAST_FROM = """
    FROM     broadcasts b
    JOIN     category_catalog c
    ON       c.id  = b.category_id
"""
SELECT_BROADCAST = "SELECT b.*, c.code AS category" + BROADCAST_FROM


def broadcasts(
    conn: Connection,
    kind: str | None = None,
    category: str | None = None,
    featured: bool | None = None,
    limit: int | None = None,
    offset: int = 0,
    sort: str = "views",
    is_live: bool = False,
) -> list[dict]:
    order = "b.id DESC" if sort == "latest" else "b.view_count DESC, b.id"
    sql = (
        SELECT_BROADCAST
        + f"""
            WHERE    (:kind IS NULL OR b.broadcast_type = :kind)
            AND      (:category IS NULL OR c.code = :category)
            AND      (:featured IS NULL OR b.is_featured = :featured)
            AND      (:is_live = 0 OR (
                         b.started_at IS NOT NULL
                AND      b.ended_at IS NULL
                AND      (b.video_url IS NULL OR b.video_url NOT LIKE :loops)
            ))
            ORDER BY {order}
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
        "is_live": is_live,
        "loops": LOOPS,
        "size": limit,
        "offset": offset,
    }
    items = [dict(row) for row in conn.execute(text(sql), params).mappings()]
    if not items:
        return []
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


def change_product(
    conn: Connection, route_key: str, product_id: int, is_removal: bool
) -> int | None:
    room = lock_broadcast(conn, route_key)
    if room["ended_at"] is not None:
        raise AppError(409, "BROADCAST_ENDED", "종료된 방송의 상품은 바꿀 수 없습니다.")
    params = {"broadcast_id": room["id"], "product_id": product_id}
    sql = """
        SELECT   bp.product_id
               , bp.display_order
               , COALESCE(p.is_deleted, 1) AS is_deleted
        FROM     broadcast_products bp
        LEFT JOIN product_catalog p
        ON       p.id            = bp.product_id
        WHERE    bp.broadcast_id = :broadcast_id
        ORDER BY is_deleted, bp.display_order
    """
    links = {row.product_id: row for row in conn.execute(text(sql), params)}
    target = links.pop(product_id, None)
    if target is None or (not is_removal and target.is_deleted):
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")

    def move(old: int, new: int) -> None:
        sql = """
            UPDATE   broadcast_products
            SET      display_order = :new
            WHERE    broadcast_id  = :broadcast_id
            AND      display_order = :old
        """
        conn.execute(text(sql), {**params, "old": old, "new": new})

    order = target.display_order
    orders = [row.display_order for row in links.values()]
    if is_removal:
        sql = """
            DELETE FROM broadcast_products
            WHERE       broadcast_id = :broadcast_id
            AND         product_id   = :product_id
        """
        conn.execute(text(sql), params)
        if order == 0 and orders:
            move(orders[0], 0)
    elif order == 0:
        return None
    elif 0 in orders:
        # 순서가 중복되지 않도록 기존 대표를 빈 번호에 잠시 옮긴다.
        free = max(order, max(orders)) + 1
        move(0, free)
        move(order, 0)
        move(free, order)
    else:
        move(order, 0)
    return room["id"]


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


def toggle_like(conn: Connection, item_id: int, user_id: int) -> dict:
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


def watch(conn: Connection, route_key: str, browser_id: str) -> None:
    now = datetime.now(UTC).replace(tzinfo=None)
    params = {
        "id": broadcast_id(conn, route_key),
        "browser_id": browser_id,
        "now": now,
        "since": now - REWATCH_AFTER,
        "loops": LOOPS,
    }
    # 확인과 저장을 한 문장으로 합치면 동시 시청자끼리 잠금을 기다리므로 나눈다.
    can_record = conn.execute(
        text("""
            SELECT   1
            FROM     broadcasts b
            WHERE    b.id              = :id
            AND      b.broadcast_type  = 'live'
            AND      b.started_at     IS NOT NULL
            AND      b.ended_at       IS NULL
            AND      (b.video_url IS NULL OR b.video_url NOT LIKE :loops)
            AND      NOT EXISTS (
                         SELECT   1
                         FROM     broadcast_watches w
                         WHERE    w.broadcast_id = b.id
                         AND      w.browser_id   = :browser_id
                         AND      w.watched_at   > :since
                     )
        """),
        params,
    ).scalar()
    if not can_record:
        return
    conn.execute(
        text("""
            INSERT INTO broadcast_watches (broadcast_id
                                         , browser_id
                                         , watched_at
                                          )
            VALUES      (:id
                       , :browser_id
                       , :now
                        )
        """),
        params,
    )


def escape_like(value: str) -> str:
    # 제목에 든 %와 _를 글자 그대로 찾는다.
    return value.replace("!", "!!").replace("%", "!%").replace("_", "!_")


def kst_midnight(day: date) -> datetime:
    # DB와 같은 시간대 없는 UTC 시각으로 바꾼다.
    return datetime.combine(day, time(), KST).astimezone(UTC).replace(tzinfo=None)


def history(
    conn: Connection,
    title: str | None,
    start_date: date | None,
    end_date: date | None,
    limit: int,
    offset: int,
) -> dict:
    where = """
        FROM     broadcasts
        WHERE    broadcast_type  = 'live'
        AND      started_at     IS NOT NULL
        AND      (video_url IS NULL OR video_url NOT LIKE :loops)
        AND      (:pattern IS NULL OR title LIKE :pattern ESCAPE '!')
        AND      (:since IS NULL OR started_at >= :since)
        AND      (:until IS NULL OR started_at < :until)
    """
    params = {
        "loops": LOOPS,
        "pattern": f"%{escape_like(title.strip())}%" if title else None,
        "since": kst_midnight(start_date) if start_date else None,
        "until": kst_midnight(end_date + timedelta(days=1)) if end_date else None,
        "size": limit,
        "offset": offset,
    }
    sql = (
        """
        SELECT   id
               , route_key
               , title
               , started_at
               , ended_at
        """
        + where
        + """
        ORDER BY started_at DESC
               , id DESC
        LIMIT    :size
        OFFSET   :offset
        """
    )
    return {
        "total": conn.execute(text("SELECT COUNT(*)" + where), params).scalar(),
        "items": [dict(row) for row in conn.execute(text(sql), params).mappings()],
    }


def search(conn: Connection, q: str, after_id: int, limit: int, offset: int) -> dict:
    filters = """
        WHERE    b.broadcast_type IN ('live', 'replay')
        AND      (b.title LIKE :pattern
                  OR b.video_title LIKE :pattern
                  OR EXISTS (
                      SELECT   1
                      FROM     broadcast_products bp
                      JOIN     product_catalog p
                      ON       p.id            = bp.product_id
                      WHERE    bp.broadcast_id = b.id
                      AND      p.is_deleted    = 0
                      AND      p.name LIKE :pattern
                  ))
        AND      (b.ended_at IS NULL OR b.is_recording_enabled)
        AND      (b.video_url IS NULL OR b.video_url NOT LIKE :loops)
    """
    pattern = {"pattern": f"%{q.strip()}%", "loops": LOOPS}
    total_count = conn.execute(
        text("SELECT COUNT(*)" + BROADCAST_FROM + filters), pattern
    ).scalar_one()
    if offset >= total_count:
        return {**page([], limit), "total_count": total_count}

    sql = (
        SELECT_BROADCAST
        + filters
        + """
        AND      b.id > :cursor
        ORDER BY b.id
        LIMIT    :size
        OFFSET   :offset
        """
    )
    params = pattern | {"cursor": after_id, "size": limit + 1, "offset": offset}
    items = [dict(row) for row in conn.execute(text(sql), params).mappings()]
    result = page(items, limit)
    items = result["items"]
    for item in items:
        item["broadcast_key"] = item["route_key"]
        item["broadcast_title"] = item["title"]
        item["video_title"] = item["video_title"] or item["title"]
        item["playback_type"] = item["broadcast_type"]
    if items:
        attach_tags(conn, items)
        attach_products(conn, items, include_all=False)
    result["total_count"] = total_count
    return result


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
                                  , thumbnail_url
                                  , is_recording_enabled
                                   )
            VALUES      (:route_key
                       , :category_id
                       , 'live'
                       , :title
                       , :thumbnail_url
                       , :is_recording_enabled
                        )
        """),
        payload.model_dump() | {"route_key": route_key},
    )
    return detail(conn, route_key)


def remove(conn: Connection, route_key: str) -> None:
    room = lock_broadcast(conn, route_key)
    if room["started_at"] is not None:
        raise AppError(
            409, "BROADCAST_STARTED", "이미 시작한 방송은 제거할 수 없습니다."
        )
    for table in (
        "broadcast_tags",
        "broadcast_products",
        "broadcast_likes",
        "chat_messages",
        "studio_sessions",
    ):
        conn.execute(text(f"DELETE FROM {table} WHERE broadcast_id = :id"), room)
    conn.execute(text("DELETE FROM broadcasts WHERE id = :id"), room)
