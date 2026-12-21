from asyncio import FIRST_COMPLETED, create_task, gather, wait, wait_for
from secrets import compare_digest
from typing import cast

from anyio import CancelScope
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, SecretStr

from app.core.config import Settings
from app.live.signaling_service import MarketSignaling, Participant, Role, Signal

router = APIRouter(tags=["라이브 영상"])


class Join(BaseModel):
    role: Role
    publisher_key: str = Field(default="", max_length=1024)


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
    room = cast(MarketSignaling, websocket.app.state.market_signaling)
    await relay_signaling(websocket, room, key)


@router.websocket("/live/broadcasts/103/signaling")
async def studio_signaling(websocket: WebSocket) -> None:
    settings = cast(Settings, websocket.app.state.settings)
    origin = websocket.headers.get("origin")
    # TLS가 앞단 프록시에서 종료되어도 공개 HTTPS 페이지와 같은 Origin을 허용합니다.
    if (
        origin != f"https://{websocket.url.netloc}"
        and origin not in settings.cors_allowed_origins
    ):
        await websocket.close(code=1008)
        return
    room = cast(MarketSignaling, websocket.app.state.studio_signaling)
    await relay_signaling(websocket, room)


async def relay_signaling(
    websocket: WebSocket, room: MarketSignaling, key: SecretStr | None = None
) -> None:
    await websocket.accept()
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
        participant = room.join(join.role)
        if participant is None:
            await websocket.close(code=1008, reason="이미 송출 중입니다.")
            return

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
        if participant is not None:
            room.leave(participant)
        for task in tasks:
            task.cancel()
        with CancelScope(shield=True):
            await gather(*tasks, return_exceptions=True)
    if has_invalid_message:
        await websocket.close(code=1008, reason="시그널링 메시지를 확인해 주세요.")
