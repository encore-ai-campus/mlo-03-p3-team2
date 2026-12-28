from fastapi import APIRouter

from user.auth.dependencies import CurrentUser
from user.db import Conn

from . import repository
from .schemas import Category, Channel, ChannelDetail, PopularKeyword

router = APIRouter(tags=["카탈로그"])


@router.get("/categories", response_model=list[Category])
def categories(conn: Conn) -> list[dict]:
    return repository.categories(conn)


@router.get("/popular-keywords", response_model=list[PopularKeyword])
def keywords(conn: Conn) -> list[dict]:
    return repository.keywords(conn)


@router.get("/channels", response_model=list[Channel])
def channels(conn: Conn) -> list[dict]:
    return repository.channels(conn)


@router.get("/channels/{channel_id}", response_model=ChannelDetail)
def channel(channel_id: int, conn: Conn) -> dict:
    return repository.channel(conn, channel_id)


@router.post("/channels/{channel_id}/follow", response_model=ChannelDetail)
def follow(channel_id: int, user: CurrentUser, conn: Conn) -> dict:
    return repository.set_follow(conn, channel_id, user.id, True)


@router.delete("/channels/{channel_id}/follow", response_model=ChannelDetail)
def unfollow(channel_id: int, user: CurrentUser, conn: Conn) -> dict:
    return repository.set_follow(conn, channel_id, user.id, False)
