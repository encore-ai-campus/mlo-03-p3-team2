from sqlalchemy import Connection, text

from live.db import Database
from live.errors import AppError

from .schemas import SessionUpdate


def for_update(conn: Connection, sql: str) -> str:
    # 테스트용 SQLite는 행 잠금을 지원하지 않는다.
    return sql if conn.dialect.name == "sqlite" else sql + " FOR UPDATE"


def session(conn: Connection, session_id: int, lock: bool = False) -> dict:
    sql = "SELECT * FROM studio_sessions WHERE id = :id"
    row = (
        conn.execute(
            text(for_update(conn, sql) if lock else sql),
            {"id": session_id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return dict(row)


def lock_broadcast(conn: Connection, route_key: str) -> dict:
    # 같은 방송의 시작·수신·종료를 차례로 처리하도록 방송 행을 먼저 잠근다.
    sql = """
        SELECT   id
               , started_at
               , ended_at
               , is_recording_enabled
        FROM     broadcasts
        WHERE    route_key      = :key
        AND      broadcast_type = 'live'
    """
    row = (
        conn.execute(text(for_update(conn, sql)), {"key": route_key}).mappings().first()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return dict(row)


def open_session_id(conn: Connection, broadcast_id: int) -> int | None:
    return conn.execute(
        text("""
            SELECT   id
            FROM     studio_sessions
            WHERE    broadcast_id   = :room
            AND      stream_status <> 'ended'
            ORDER BY id DESC
            LIMIT    1
        """),
        {"room": broadcast_id},
    ).scalar()


def start(conn: Connection, route_key: str) -> dict:
    room = lock_broadcast(conn, route_key)
    if room["ended_at"] is not None:
        raise AppError(
            409, "BROADCAST_ENDED", "종료된 방송입니다. 새 방송을 만들어 주세요."
        )
    session_id = open_session_id(conn, room["id"])
    if session_id is None:
        session_id = conn.execute(
            text("""
                INSERT INTO studio_sessions (broadcast_id
                                           , stream_status
                                            )
                VALUES      (:room
                           , 'idle'
                            )
            """),
            {"room": room["id"]},
        ).lastrowid
    return session(conn, session_id) | {
        "is_recording_enabled": room["is_recording_enabled"]
    }


def publish(conn: Connection, route_key: str) -> dict:
    room = lock_broadcast(conn, route_key)
    session_id = open_session_id(conn, room["id"])
    if session_id is None:
        raise AppError(404, "NO_OPEN_SESSION", "진행 중인 송출 세션이 없습니다.")
    # 재연결 알림이 다시 와도 처음 시작한 시각을 유지한다.
    conn.execute(
        text("""
            UPDATE   studio_sessions
            SET      stream_status = 'publishing'
                   , started_at    = CURRENT_TIMESTAMP(6)
            WHERE    id            = :id
            AND      stream_status = 'idle'
        """),
        {"id": session_id},
    )
    conn.execute(
        text("""
            UPDATE   broadcasts
            SET      started_at = CURRENT_TIMESTAMP(6)
            WHERE    id         = :room
            AND      started_at IS NULL
        """),
        {"room": room["id"]},
    )
    return room


def save_thumbnail(conn: Connection, route_key: str) -> None:
    conn.execute(
        text("""
            UPDATE   broadcasts
            SET      thumbnail_url  = :url
            WHERE    route_key      = :route_key
            AND      thumbnail_url IS NULL
        """),
        {"route_key": route_key, "url": f"/media/replays/{route_key}.jpg"},
    )


def update_peak_viewer_connections(db: Database, room_id: int, count: int) -> None:
    with db.connect() as conn:
        conn.execute(
            text("""
                UPDATE   studio_sessions
                SET      peak_viewer_connections = :count
                WHERE    broadcast_id            = :room
                AND      stream_status           = 'publishing'
                AND      peak_viewer_connections < :count
            """),
            {"room": room_id, "count": count},
        )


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
    room_id = session(conn, session_id)["broadcast_id"]
    # 시작 API와 같은 순서(방송 → 세션)로 잠근다.
    conn.execute(
        text(for_update(conn, "SELECT id FROM broadcasts WHERE id = :room")),
        {"room": room_id},
    )
    current = session(conn, session_id, lock=True)
    if current["stream_status"] == "ended":
        return current
    conn.execute(
        text("""
            UPDATE   studio_sessions
            SET      stream_status = 'ended'
                   , ended_at      = CURRENT_TIMESTAMP(6)
            WHERE    id            = :id
        """),
        {"id": session_id},
    )
    conn.execute(
        text("""
            UPDATE   broadcasts
            SET      ended_at = CURRENT_TIMESTAMP(6)
            WHERE    id       = :room
            AND      ended_at IS NULL
        """),
        {"room": room_id},
    )
    return session(conn, session_id)
