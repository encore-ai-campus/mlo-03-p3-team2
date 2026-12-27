from fastapi import APIRouter

from user.auth.dependencies import CurrentUser
from user.db import Conn

from . import repository
from .schemas import Message, MessageInput

router = APIRouter(tags=["채팅"], prefix="/broadcasts/{route_key}/chat")


@router.get("", response_model=list[Message])
def recent(route_key: str, conn: Conn) -> list[dict]:
    return repository.recent(conn, route_key)


@router.post("", response_model=Message)
def send(route_key: str, message: MessageInput, conn: Conn, user: CurrentUser) -> dict:
    return repository.send(conn, route_key, user.id, message.body)
