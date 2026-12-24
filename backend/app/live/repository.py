from datetime import UTC, datetime
from secrets import token_urlsafe

from sqlalchemy import text

from app.db.connection import Database


class LiveBroadcastRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create(self, title: str) -> tuple[int, str, datetime]:
        broadcast_key = f"live-{token_urlsafe(18)}"
        with self.database.connect() as connection:
            result = connection.execute(
                text(
                    "INSERT INTO live_broadcasts (broadcast_key, title, status) "
                    "VALUES (:broadcast_key, :title, 'pending')"
                ),
                {"broadcast_key": broadcast_key, "title": title},
            )
            broadcast_id = int(result.lastrowid or 0)
            connection.commit()
        if broadcast_id <= 0:
            raise RuntimeError("생성된 방송 ID를 확인하지 못했습니다.")
        return broadcast_id, broadcast_key, datetime.now(UTC)

    def mark_live(self, broadcast_id: int) -> None:
        with self.database.connect() as connection:
            result = connection.execute(
                text(
                    "UPDATE live_broadcasts SET status = 'live', "
                    "started_at = CURRENT_TIMESTAMP, ended_at = NULL "
                    "WHERE id = :broadcast_id"
                ),
                {"broadcast_id": broadcast_id},
            )
            if result.rowcount != 1:
                raise KeyError(f"방송을 찾을 수 없습니다: {broadcast_id}")
            connection.commit()

    def mark_ended(self, broadcast_id: int) -> None:
        with self.database.connect() as connection:
            connection.execute(
                text(
                    "UPDATE live_broadcasts SET status = 'ended', "
                    "ended_at = CURRENT_TIMESTAMP WHERE id = :broadcast_id"
                ),
                {"broadcast_id": broadcast_id},
            )
            connection.commit()

    def list_live_ids(self) -> set[int]:
        with self.database.connect() as connection:
            rows = connection.execute(
                text("SELECT id FROM live_broadcasts WHERE status = 'live'")
            )
            return {int(row[0]) for row in rows}
