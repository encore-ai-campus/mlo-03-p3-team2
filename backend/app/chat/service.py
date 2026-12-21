from asyncio import Queue

from app.chat.schemas import ChatMessage


class ChatService:
    def __init__(self) -> None:
        self.rooms: dict[str, set[Queue[ChatMessage | None]]] = {}

    def subscribe(self, broadcast_key: str) -> Queue[ChatMessage | None]:
        queue: Queue[ChatMessage | None] = Queue(maxsize=100)
        self.rooms.setdefault(broadcast_key, set()).add(queue)
        return queue

    def unsubscribe(self, broadcast_key: str, queue: Queue[ChatMessage | None]) -> None:
        room = self.rooms[broadcast_key]
        room.remove(queue)
        if not room:
            del self.rooms[broadcast_key]

    def publish(self, broadcast_key: str, message: ChatMessage) -> None:
        for queue in self.rooms.get(broadcast_key, ()):
            if queue.full():
                # 처리가 지연된 연결은 종료합니다.
                while not queue.empty():
                    queue.get_nowait()
                queue.put_nowait(None)
            else:
                queue.put_nowait(message)
