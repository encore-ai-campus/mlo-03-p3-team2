from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from secrets import compare_digest, token_urlsafe
from typing import Protocol

# 목업 방송(라이브 101~, 숏클립 301~, 다시보기 401~)이 쓰는 주소는 건너뜁니다.
DEMO_IDS = range(101, 500)
# 만들기만 하고 송출을 시작하지 않은 방송을 정리하는 시간입니다.
PENDING_TTL = timedelta(minutes=1)


@dataclass
class LiveBroadcast:
    id: int
    title: str
    broadcast_key: str = field(default_factory=lambda: token_urlsafe(18))
    publisher_key: str = field(default_factory=lambda: token_urlsafe(32))
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None


class BroadcastRepository(Protocol):
    def create(self, title: str) -> tuple[int, str, datetime]: ...

    def mark_live(self, broadcast_id: int) -> None: ...

    def mark_ended(self, broadcast_id: int) -> None: ...

    def list_live_ids(self) -> set[int]: ...


class LiveBroadcastRegistry:
    """시그널링 상태를 보관하고 방송 메타데이터를 선택적으로 DB에 기록합니다."""

    def __init__(self, repository: BroadcastRepository | None = None) -> None:
        self._repository = repository
        self._broadcasts: dict[int, LiveBroadcast] = {}
        self._next_id = 1

    def create(self, title: str) -> LiveBroadcast:
        self._discard_pending()
        if self._repository is None:
            if self._next_id in DEMO_IDS:
                self._next_id = DEMO_IDS.stop
            broadcast = LiveBroadcast(self._next_id, title)
            self._next_id += 1
        else:
            broadcast_id, broadcast_key, created_at = self._repository.create(title)
            broadcast = LiveBroadcast(
                broadcast_id, title, broadcast_key=broadcast_key, created_at=created_at
            )
        self._broadcasts[broadcast.id] = broadcast
        return broadcast

    def can_publish(self, broadcast_id: int, publisher_key: str) -> bool:
        broadcast = self._broadcasts.get(broadcast_id)
        return broadcast is not None and compare_digest(
            publisher_key.encode("utf-8"), broadcast.publisher_key.encode("utf-8")
        )

    def start(self, broadcast_id: int) -> None:
        if self._repository is not None:
            self._repository.mark_live(broadcast_id)
        self._broadcasts[broadcast_id].started_at = datetime.now(UTC)

    def end(self, broadcast_id: int) -> None:
        if self._repository is not None:
            self._repository.mark_ended(broadcast_id)
        self._broadcasts.pop(broadcast_id, None)

    def list_live(self) -> list[LiveBroadcast]:
        """DB 상태가 live이고 이 프로세스에서 송출 중인 방을 최근 순서로 반환합니다."""
        live_ids = (
            self._repository.list_live_ids() if self._repository is not None else None
        )
        return [
            broadcast
            for broadcast in reversed(self._broadcasts.values())
            if broadcast.started_at is not None
            and (live_ids is None or broadcast.id in live_ids)
        ]

    def _discard_pending(self) -> None:
        expired_at = datetime.now(UTC) - PENDING_TTL
        for broadcast in list(self._broadcasts.values()):
            if broadcast.started_at is None and broadcast.created_at < expired_at:
                if self._repository is not None:
                    self._repository.mark_ended(broadcast.id)
                del self._broadcasts[broadcast.id]
