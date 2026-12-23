from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from secrets import compare_digest, token_urlsafe

# 목업 방송(라이브 101~, 숏클립 301~, 다시보기 401~)이 쓰는 주소는 건너뜁니다.
DEMO_IDS = range(101, 500)
# 만들기만 하고 송출을 시작하지 않은 방송을 정리하는 시간입니다.
PENDING_TTL = timedelta(minutes=1)


@dataclass
class LiveBroadcast:
    id: int
    title: str
    publisher_key: str = field(default_factory=lambda: token_urlsafe(32))
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None


class LiveBroadcastRegistry:
    """진행 중인 방송을 메모리에 보관합니다. 서버를 재시작하면 번호는 다시 1부터입니다."""

    def __init__(self) -> None:
        self._broadcasts: dict[int, LiveBroadcast] = {}
        self._next_id = 1

    def create(self, title: str) -> LiveBroadcast:
        self._discard_pending()
        if self._next_id in DEMO_IDS:
            self._next_id = DEMO_IDS.stop
        broadcast = LiveBroadcast(self._next_id, title)
        self._broadcasts[broadcast.id] = broadcast
        self._next_id += 1
        return broadcast

    def can_publish(self, broadcast_id: int, publisher_key: str) -> bool:
        broadcast = self._broadcasts.get(broadcast_id)
        return broadcast is not None and compare_digest(
            publisher_key.encode("utf-8"), broadcast.publisher_key.encode("utf-8")
        )

    def start(self, broadcast_id: int) -> None:
        self._broadcasts[broadcast_id].started_at = datetime.now(UTC)

    def end(self, broadcast_id: int) -> None:
        self._broadcasts.pop(broadcast_id, None)

    def list_live(self) -> list[LiveBroadcast]:
        """송출 중인 방송을 최근에 만든 순서로 반환합니다."""
        return [
            broadcast
            for broadcast in reversed(self._broadcasts.values())
            if broadcast.started_at is not None
        ]

    def _discard_pending(self) -> None:
        expired_at = datetime.now(UTC) - PENDING_TTL
        for broadcast in list(self._broadcasts.values()):
            if broadcast.started_at is None and broadcast.created_at < expired_at:
                del self._broadcasts[broadcast.id]
