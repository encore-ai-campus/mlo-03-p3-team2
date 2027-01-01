import asyncio
import logging
from itertools import islice

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import State

from live.auth.dependencies import CurrentUser, Member, authenticate, require_admin
from live.broadcast.repository import broadcast_id, like_count
from live.db import Conn, Cursor, Database, require_writable
from live.errors import AppError
from live.studio.repository import update_peak_viewer_connections

from . import repository
from .schemas import Join, Message, MessageInput

router = APIRouter(tags=["채팅"], prefix="/broadcasts/{route_key}")
logger = logging.getLogger(__name__)


class Room:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.viewers: set[WebSocket] = set()
        self.is_count_pending = False
        self.is_like_pending = False
        self.liked_by: dict[int, str] = {}
        self.lock = asyncio.Lock()

    async def publish(
        self, db: Database, room_id: int, user: Member, body: str
    ) -> Message:
        # 단일 워커에서 같은 방송의 저장 순서와 전송 순서를 맞춘다.
        async with self.lock:
            message = await run_in_threadpool(save_message, db, room_id, user, body)
            await self.send_all({"type": "message", **message.model_dump(mode="json")})
            return message

    async def set_notice(self, db: Database, room_id: int, body: str | None) -> None:
        async with self.lock:
            await run_in_threadpool(save_notice, db, room_id, body)
            await self.send_all({"type": "notice", "body": body})

    async def send_viewer_count(self, db: Database, room_id: int) -> None:
        # 1초 동안 들어오고 나간 시청자를 모아 한 번만 보낸다.
        if self.is_count_pending:
            return
        self.is_count_pending = True
        await asyncio.sleep(1)
        self.is_count_pending = False
        count = len(self.viewers)
        await self.send_all({"type": "viewers", "count": count})
        if count == 0 or db.settings.db_read_only:
            return
        try:
            await run_in_threadpool(update_peak_viewer_connections, db, room_id, count)
        except Exception:
            logger.exception("최대 동시 시청자 수 기록 실패 (방송 ID: %s)", room_id)

    async def send_likes(self, db: Database, room_id: int) -> None:
        if self.is_like_pending:
            return
        self.is_like_pending = True
        await asyncio.sleep(1)
        self.is_like_pending = False
        async with self.lock:
            client_ids = list(islice(self.liked_by.values(), 36))
            self.liked_by.clear()
            if not self.clients:
                return
            try:
                count = await run_in_threadpool(get_like_count, db, room_id)
            except Exception:
                logger.exception("좋아요 수 조회 실패 (방송 ID: %s)", room_id)
                return
            await self.send_all(
                {"type": "like", "like_count": count, "client_ids": client_ids}
            )

    async def send_all(self, event: dict) -> None:
        for client in self.clients.copy():
            try:
                await client.send_json(event)
            except (WebSocketDisconnect, RuntimeError, OSError):
                self.clients.discard(client)


def save_message(db: Database, room_id: int, user: Member, body: str) -> Message:
    with db.connect() as conn:
        return Message.model_validate(repository.send(conn, room_id, user, body))


def save_notice(db: Database, room_id: int, body: str | None) -> None:
    with db.connect() as conn:
        repository.set_notice(conn, room_id, body)


@router.get("/chat", response_model=list[Message])
def messages(route_key: str, conn: Conn, after_id: Cursor | None = None) -> list[dict]:
    if after_id is None:
        return repository.recent(conn, route_key)
    return repository.after(conn, route_key, after_id)


@router.post("/chat", response_model=Message, dependencies=[Depends(require_writable)])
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


@router.put(
    "/notice",
    response_model=MessageInput,
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
async def put_notice(
    request: Request, route_key: str, notice: MessageInput
) -> MessageInput:
    await change_notice(request.app.state, route_key, notice.body)
    return notice


@router.delete(
    "/notice",
    status_code=204,
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
async def delete_notice(request: Request, route_key: str) -> None:
    await change_notice(request.app.state, route_key, None)


async def change_notice(state: State, route_key: str, body: str | None) -> None:
    room_id = await run_in_threadpool(get_room_id, state.database, route_key)
    room = state.rooms.get(room_id) or Room()
    await room.set_notice(state.database, room_id, body)


def get_like_count(db: Database, room_id: int) -> int:
    with db.connect() as conn:
        return like_count(conn, room_id)


def get_room_state(db: Database, room_id: int) -> tuple[str | None, int]:
    with db.connect() as conn:
        return repository.notice(conn, room_id), like_count(conn, room_id)


def get_room_id(db: Database, route_key: str) -> int:
    with db.connect() as conn:
        return broadcast_id(conn, route_key, live_only=True)


@router.websocket("/chat")
async def chat(websocket: WebSocket, route_key: str) -> None:
    state = websocket.app.state
    db = state.database
    await websocket.accept()
    try:
        join = Join.model_validate_json(await websocket.receive_text())
        token = join.access_token
        if token is not None:
            await run_in_threadpool(authenticate, state, token)
        room_id = await run_in_threadpool(get_room_id, db, route_key)
        can_send = token is not None and not db.settings.db_read_only
        notice, count = await run_in_threadpool(get_room_state, db, room_id)
        await websocket.send_json(
            {
                "type": "ready",
                "can_send": can_send,
                "notice": notice,
                "like_count": count,
            }
        )
        room = state.rooms.setdefault(room_id, Room())
        room.clients.add(websocket)
        asyncio.create_task(room.send_likes(db, room_id))
        if join.is_viewer:
            room.viewers.add(websocket)
        asyncio.create_task(room.send_viewer_count(db, room_id))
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
            room.viewers.discard(websocket)
            asyncio.create_task(room.send_viewer_count(db, room_id))
            if not room.clients and state.rooms.get(room_id) is room:
                state.rooms.pop(room_id, None)
    except WebSocketDisconnect:
        return
    except ValidationError:
        await websocket.close(code=1008)
    except AppError as exc:
        code = {401: 4401, 404: 1008}.get(exc.status_code, 1011)
        await websocket.close(code=code)
