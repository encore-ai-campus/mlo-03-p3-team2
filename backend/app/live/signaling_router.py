from asyncio import FIRST_COMPLETED, create_task, gather, wait, wait_for
from secrets import compare_digest
from typing import Annotated, cast

from anyio import CancelScope
from fastapi import APIRouter, Path, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, SecretStr
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.live.broadcast_service import LiveBroadcastRegistry
from app.live.signaling_service import MarketSignaling, Participant, Role, Signal

router = APIRouter(tags=["라이브 영상"])


class Join(BaseModel):
    role: Role
    publisher_key: str = Field(default="", max_length=1024)
    is_preview: bool = False


async def receive_message(websocket: WebSocket) -> str:
    message = await websocket.receive()
    if message["type"] == "websocket.disconnect":
        raise WebSocketDisconnect(message["code"])
    body = message.get("text")
    if not isinstance(body, str) or len(body) > 64_000:
        raise ValueError("잘못된 시그널링 메시지")
    return body


async def receive_signals(
    websocket: WebSocket, room: MarketSignaling, participant: Participant
) -> None:
    while True:
        signal = Signal.model_validate_json(await receive_message(websocket))
        if not room.relay(participant, signal):
            raise ValueError("허용되지 않은 시그널링 메시지")


async def send_signals(websocket: WebSocket, participant: Participant) -> None:
    while (message := await participant.outbox.get()) is not None:
        await websocket.send_json(message)
    await websocket.close(code=1013, reason="시그널링 수신이 지연됐습니다.")


@router.websocket("/live/broadcasts/market/signaling")
async def market_signaling(websocket: WebSocket) -> None:
    settings = cast(Settings, websocket.app.state.settings)
    key = settings.live_publisher_key
    origin = websocket.headers.get("origin")
    if key is None or origin not in settings.cors_allowed_origins:
        await websocket.close(code=1008)
        return
    await relay_signaling(websocket, key=key)


@router.websocket("/live/broadcasts/{broadcast_id:int}/signaling")
async def studio_signaling(
    websocket: WebSocket, broadcast_id: Annotated[int, Path(ge=1)]
) -> None:
    settings = cast(Settings, websocket.app.state.settings)
    origin = websocket.headers.get("origin")
    # TLS가 앞단 프록시에서 종료되어도 공개 HTTPS 페이지와 같은 Origin을 허용합니다.
    if (
        origin != f"https://{websocket.url.netloc}"
        and origin not in settings.cors_allowed_origins
    ):
        await websocket.close(code=1008)
        return
    await relay_signaling(websocket, broadcast_id=broadcast_id)


async def relay_signaling(
    websocket: WebSocket,
    *,
    key: SecretStr | None = None,
    broadcast_id: int | None = None,
) -> None:
    await websocket.accept()
    room = None
    studio_rooms = cast(dict[int, MarketSignaling], websocket.app.state.studio_rooms)
    broadcasts = cast(LiveBroadcastRegistry, websocket.app.state.live_broadcasts)
    participant = None
    tasks = []
    has_invalid_message = False
    try:
        join = Join.model_validate_json(
            await wait_for(receive_message(websocket), timeout=10)
        )
        if (
            key is not None
            and join.role == "publisher"
            and not compare_digest(
                join.publisher_key.encode("utf-8"),
                key.get_secret_value().encode("utf-8"),
            )
        ):
            await websocket.close(code=1008, reason="송출 키를 확인해 주세요.")
            return
        if (
            broadcast_id is not None
            and join.role == "publisher"
            and not broadcasts.can_publish(broadcast_id, join.publisher_key)
        ):
            await websocket.close(code=1008, reason="송출할 수 없는 방송입니다.")
            return
        # 방 조회·생성과 참가 사이에 await를 두지 않아 빈 방 정리와 엇갈리지 않습니다.
        if broadcast_id is None:
            room = cast(MarketSignaling, websocket.app.state.market_signaling)
        else:
            room = studio_rooms.get(broadcast_id)
            if room is None:
                room = studio_rooms[broadcast_id] = MarketSignaling()
        participant = room.join(join.role, join.is_preview)
        if participant is None:
            await websocket.close(code=1008, reason="이미 송출 중입니다.")
            return
        if broadcast_id is not None and participant.role == "publisher":
            await run_in_threadpool(broadcasts.start, broadcast_id)

        tasks = [
            create_task(receive_signals(websocket, room, participant)),
            create_task(send_signals(websocket, participant)),
        ]
        done, _ = await wait(tasks, return_when=FIRST_COMPLETED)
        for task in done:
            task.result()
    except WebSocketDisconnect:
        pass
    except (ValueError, TimeoutError):
        has_invalid_message = True
    finally:
        if room is not None and participant is not None:
            room.leave(participant)
            if broadcast_id is not None and participant.role == "publisher":
                broadcasts.end(broadcast_id)
            if broadcast_id is not None and room.publisher is None and not room.viewers:
                del studio_rooms[broadcast_id]
        for task in tasks:
            task.cancel()
        with CancelScope(shield=True):
            await gather(*tasks, return_exceptions=True)
    if has_invalid_message:
        await websocket.close(code=1008, reason="시그널링 메시지를 확인해 주세요.")
