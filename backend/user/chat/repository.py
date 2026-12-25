from sqlalchemy import Connection, text

from user.broadcast.repository import broadcast_id
from user.db import one, rows

MESSAGES = """
    SELECT   m.id
           , m.broadcast_id
           , m.body
           , m.sent_at
           , u.login_id
    FROM     chat_messages m
    JOIN     users u
    ON       u.id = m.user_id
"""


def recent(conn: Connection, route_key: str) -> list[dict]:
    room = broadcast_id(conn, route_key, live_only=True)
    return rows(
        conn,
        MESSAGES
        + """
            WHERE    m.broadcast_id = :id
            ORDER BY m.sent_at DESC
                   , m.id DESC
            LIMIT    60
        """,
        id=room,
    )[::-1]


def send(conn: Connection, route_key: str, user_id: int, body: str) -> dict:
    room = broadcast_id(conn, route_key, live_only=True)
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
        {"id": room, "user": user_id, "body": body},
    )
    return one(conn, MESSAGES + "    WHERE    m.id = :id", id=result.lastrowid)
