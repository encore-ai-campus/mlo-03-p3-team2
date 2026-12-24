import asyncio
from asyncio import Queue
from typing import cast

from anyio import CancelScope
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.chat.schemas import ChatConnect, ChatInput, ChatMessage
from app.chat.service import ChatService
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import read_access_token
from app.db.connection import Database
from user.auth.repository import UserRepository
from user.auth.service import AuthService

router = APIRouter()


async def receive_text(socket: WebSocket) -> str:
    event = await socket.receive()
    if event["type"] == "websocket.disconnect":
        raise WebSocketDisconnect(event["code"])
    return cast(str, event.get("text") or "")


def get_login_id(database: Database, settings: Settings, token: str) -> str:
    with database.connect() as connection:
        return (
            AuthService(UserRepository(connection), settings)
            .authenticate(token)
            .login_id
        )


async def receive_messages(
    socket: WebSocket,
    service: ChatService,
    broadcast_key: str,
    token: str | None,
    login_id: str | None,
    settings: Settings,
) -> None:
    while True:
        raw = await receive_text(socket)
        if token is None or login_id is None:
            raise AppError(401, "LOGIN_REQUIRED", "로그인이 필요합니다.")
        if len(raw) > 1024:
            raise ValueError("메시지가 너무 깁니다.")
        payload = ChatInput.model_validate_json(raw)
        read_access_token(token, settings)
        service.publish(
            broadcast_key, ChatMessage(login_id=login_id, body=payload.body)
        )


async def send_messages(socket: WebSocket, queue: Queue[ChatMessage | None]) -> None:
    while (message := await queue.get()) is not None:
        await asyncio.wait_for(socket.send_json(message.model_dump()), timeout=10)


@router.websocket("/live/broadcasts/{broadcast_key}/chat")
async def live_chat(socket: WebSocket, broadcast_key: str) -> None:
    service = cast(ChatService, socket.app.state.chat)
    settings = cast(Settings, socket.app.state.settings)
    await socket.accept()
    try:
        raw = await asyncio.wait_for(receive_text(socket), timeout=5)
        if len(raw) > 8192:
            raise ValueError("로그인 요청이 너무 깁니다.")
        token = ChatConnect.model_validate_json(raw).access_token
        login_id = None
        if token is not None:
            identity_resolver = getattr(
                socket.app.state, "chat_identity_resolver", None
            )
            if identity_resolver is None:
                database = cast(Database, socket.app.state.database)
                login_id = await run_in_threadpool(
                    get_login_id, database, settings, token
                )
            else:
                login_id = await run_in_threadpool(identity_resolver, settings, token)

        queue = service.subscribe(broadcast_key)
        try:
            await socket.send_json({"type": "ready", "can_send": login_id is not None})
            tasks = (
                asyncio.create_task(
                    receive_messages(
                        socket, service, broadcast_key, token, login_id, settings
                    )
                ),
                asyncio.create_task(send_messages(socket, queue)),
            )
            try:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
            finally:
                for task in tasks:
                    task.cancel()
                with CancelScope(shield=True):
                    await asyncio.gather(*tasks, return_exceptions=True)
            await socket.close(code=1013)
        finally:
            service.unsubscribe(broadcast_key, queue)
    except WebSocketDisconnect:
        pass
    except (ValidationError, ValueError):
        await socket.close(code=1008)
    except TimeoutError:
        await socket.close(code=1013)
    except AppError as exc:
        await socket.close(code=4401 if exc.status_code == 401 else 1011)
