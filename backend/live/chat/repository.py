from sqlalchemy import Connection, text

from live.auth.dependencies import Member
from live.broadcast.repository import broadcast_id
from live.errors import AppError

MESSAGES = """
    SELECT   m.id
           , m.broadcast_id
           , m.body
           , m.sent_at
           , u.login_id
    FROM     chat_messages m
    JOIN     chat_authors u
    ON       u.id = m.user_id
"""


def recent(conn: Connection, route_key: str) -> list[dict]:
    room = broadcast_id(conn, route_key, live_only=True)
    sql = (
        MESSAGES
        + """
            WHERE    m.broadcast_id = :id
            ORDER BY m.sent_at DESC
                   , m.id DESC
            LIMIT    60
        """
    )
    return [dict(row) for row in conn.execute(text(sql), {"id": room}).mappings()][::-1]


def after(conn: Connection, route_key: str, after_id: int) -> list[dict]:
    room = broadcast_id(conn, route_key, live_only=True)
    sql = (
        MESSAGES
        + """
            WHERE    m.broadcast_id = :id
            AND      m.id           > :after_id
            ORDER BY m.id
            LIMIT    1000
        """
    )
    params = {"id": room, "after_id": after_id}
    return [dict(row) for row in conn.execute(text(sql), params).mappings()]


def send(conn: Connection, room: int, user: Member, body: str) -> dict:
    conn.execute(
        text("""
            INSERT INTO chat_authors (id, login_id)
            VALUES      (:id, :login_id)
            ON DUPLICATE KEY UPDATE login_id = :login_id
        """),
        {"id": user.id, "login_id": user.login_id},
    )
    result = conn.execute(
        text("""
            INSERT INTO chat_messages (broadcast_id
                                     , user_id
                                     , body
                                      )
            VALUES      (:id
                       , :user
                       , :body
                        )
        """),
        {"id": room, "user": user.id, "body": body},
    )
    row = (
        conn.execute(
            text(MESSAGES + "    WHERE    m.id = :id"), {"id": result.lastrowid}
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return dict(row)


def notice(conn: Connection, room: int) -> str | None:
    return conn.execute(
        text("SELECT notice_text FROM broadcasts WHERE id = :id"), {"id": room}
    ).scalar()


def set_notice(conn: Connection, room: int, body: str | None) -> None:
    conn.execute(
        text("""
            UPDATE broadcasts
            SET    notice_text = :body
            WHERE  id          = :id
        """),
        {"id": room, "body": body},
    )
