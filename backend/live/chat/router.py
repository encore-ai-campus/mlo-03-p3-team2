import asyncio

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from live.auth.dependencies import CurrentUser, Member, authenticate
from live.broadcast.repository import broadcast_id
from live.db import Conn, Database, require_writable
from live.errors import AppError

from . import repository
from .schemas import Join, Message, MessageInput

router = APIRouter(tags=["채팅"], prefix="/broadcasts/{route_key}/chat")


class Room:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.lock = asyncio.Lock()

    async def publish(
        self, db: Database, room_id: int, user: Member, body: str
    ) -> Message:
        # 단일 워커에서 같은 방송의 저장 순서와 전송 순서를 맞춘다.
        async with self.lock:
            message = await run_in_threadpool(save_message, db, room_id, user, body)
            event = {"type": "message", **message.model_dump(mode="json")}
            for client in self.clients.copy():
                try:
                    await client.send_json(event)
                except (WebSocketDisconnect, RuntimeError, OSError):
                    self.clients.discard(client)
            return message


def save_message(db: Database, room_id: int, user: Member, body: str) -> Message:
    with db.connect() as conn:
        return Message.model_validate(repository.send(conn, room_id, user, body))


@router.get("", response_model=list[Message])
def recent(route_key: str, conn: Conn) -> list[dict]:
    return repository.recent(conn, route_key)


@router.post("", response_model=Message, dependencies=[Depends(require_writable)])
async def send(
    request: Request,
    route_key: str,
    message: MessageInput,
    user: CurrentUser,
) -> Message:
    state = request.app.state
    room_id = await run_in_threadpool(get_room_id, state.database, route_key)
    room = state.rooms.get(room_id) or Room()
    return await room.publish(state.database, room_id, user, message.body)


def get_room_id(db: Database, route_key: str) -> int:
    with db.connect() as conn:
        return broadcast_id(conn, route_key, live_only=True)


@router.websocket("")
async def chat(websocket: WebSocket, route_key: str) -> None:
    state = websocket.app.state
    db = state.database
    await websocket.accept()
    try:
        token = Join.model_validate_json(await websocket.receive_text()).access_token
        if token is not None:
            await run_in_threadpool(authenticate, state, token)
        room_id = await run_in_threadpool(get_room_id, db, route_key)
        can_send = token is not None and not db.settings.db_read_only
        await websocket.send_json({"type": "ready", "can_send": can_send})
        room = state.rooms.setdefault(room_id, Room())
        room.clients.add(websocket)
        try:
            while True:
                raw = await websocket.receive_text()
                if not can_send or token is None:
                    await websocket.close(code=1008)
                    return
                message = MessageInput.model_validate_json(raw)
                user = await run_in_threadpool(authenticate, state, token)
                await room.publish(db, room_id, user, message.body)
        finally:
            room.clients.discard(websocket)
            if not room.clients and state.rooms.get(room_id) is room:
                state.rooms.pop(room_id, None)
    except WebSocketDisconnect:
        return
    except ValidationError:
        await websocket.close(code=1008)
    except AppError as exc:
        code = {401: 4401, 404: 1008}.get(exc.status_code, 1011)
        await websocket.close(code=code)
