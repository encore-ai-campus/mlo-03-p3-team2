from asyncio import Queue, QueueFull
from dataclasses import dataclass, field
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, JsonValue

Role = Literal["publisher", "viewer"]
Message = dict[str, JsonValue]


class Signal(BaseModel):
    type: Literal["offer", "answer", "candidate"]
    peer_id: str = Field(max_length=32)
    payload: dict[str, JsonValue]


@dataclass(eq=False)
class Participant:
    role: Role
    is_preview: bool = False
    peer_id: str = field(default_factory=lambda: uuid4().hex)
    outbox: Queue[Message | None] = field(default_factory=lambda: Queue(maxsize=128))
    is_overloaded: bool = False

    def send(self, message: Message) -> None:
        if self.is_overloaded:
            return
        try:
            self.outbox.put_nowait(message)
        except QueueFull:
            self.is_overloaded = True
            self.outbox.get_nowait()
            self.outbox.put_nowait(None)


class MarketSignaling:
    def __init__(self) -> None:
        self.publisher: Participant | None = None
        self.viewers: dict[str, Participant] = {}

    def join(self, role: Role, is_preview: bool = False) -> Participant | None:
        participant = Participant(role, is_preview)
        if role == "publisher":
            if self.publisher is not None:
                return None
            self.publisher = participant
            participant.send({"type": "publishing"})
            for viewer in self.viewers.values():
                participant.send({"type": "viewer_joined", "peer_id": viewer.peer_id})
        else:
            self.viewers[participant.peer_id] = participant
            participant.send({"type": "waiting"})
            if self.publisher is not None:
                self.publisher.send(
                    {"type": "viewer_joined", "peer_id": participant.peer_id}
                )
        return participant

    def count_viewers(self) -> int:
        """메인 화면의 미리보기를 뺀 시청자 수를 반환합니다."""
        return sum(not viewer.is_preview for viewer in self.viewers.values())

    def relay(self, sender: Participant, signal: Signal) -> bool:
        if sender is self.publisher and signal.type in ("offer", "candidate"):
            recipient = self.viewers.get(signal.peer_id)
        elif sender.role == "viewer" and signal.type in ("answer", "candidate"):
            if signal.peer_id != sender.peer_id:
                return True
            recipient = self.publisher
        else:
            return False
        if recipient is not None:
            recipient.send(signal.model_dump())
        return True

    def leave(self, participant: Participant) -> None:
        if participant is self.publisher:
            self.publisher = None
            # 새 송출 연결에서는 이전 SDP와 ICE 메시지가 섞이지 않도록 ID를 갱신합니다.
            viewers = list(self.viewers.values())
            self.viewers.clear()
            for viewer in viewers:
                viewer.send({"type": "broadcast_ended"})
                viewer.peer_id = uuid4().hex
                self.viewers[viewer.peer_id] = viewer
        elif participant.role == "viewer":
            self.viewers.pop(participant.peer_id, None)
            if self.publisher is not None:
                self.publisher.send(
                    {"type": "viewer_left", "peer_id": participant.peer_id}
                )
