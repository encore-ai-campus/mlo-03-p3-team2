from sqlalchemy import Connection, text

from app.core.errors import AppError
from user.broadcast.repository import broadcast_id

from .schemas import SessionUpdate


def session(conn: Connection, session_id: int) -> dict:
    row = (
        conn.execute(
            text("SELECT * FROM studio_sessions WHERE id = :id"), {"id": session_id}
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return dict(row)


def start(conn: Connection, route_key: str) -> dict:
    room = broadcast_id(conn, route_key, live_only=True)
    result = conn.execute(
        text("""
            INSERT INTO studio_sessions (broadcast_id
                                       , stream_status
                                       , started_at
                                        )
            VALUES      (:room
                       , 'publishing'
                       , CURRENT_TIMESTAMP(6)
                        )
        """),
        {"room": room},
    )
    return session(conn, result.lastrowid)


def update(conn: Connection, session_id: int, changes: SessionUpdate) -> dict:
    conn.execute(
        text("""
            UPDATE   studio_sessions
            SET      is_muted                = COALESCE(:is_muted, is_muted)
                   , peak_viewer_connections = GREATEST(peak_viewer_connections,
                                                         COALESCE(:peak_viewer_connections, 0))
            WHERE    id                      = :id
            AND      stream_status           = 'publishing'
        """),
        changes.model_dump() | {"id": session_id},
    )
    return session(conn, session_id)


def end(conn: Connection, session_id: int) -> dict:
    conn.execute(
        text("""
            UPDATE   studio_sessions
            SET      stream_status = 'ended'
                   , ended_at      = CURRENT_TIMESTAMP(6)
            WHERE    id            = :id
            AND      stream_status = 'publishing'
        """),
        {"id": session_id},
    )
    return session(conn, session_id)
