from typing import Annotated

from fastapi import APIRouter, Depends, Path

from user.auth.dependencies import CurrentUser, require_admin
from user.db import Conn

from . import repository
from .schemas import (
    Category,
    Channel,
    ChannelDetail,
    ChannelInput,
    ChannelPatch,
    PopularKeyword,
)

router = APIRouter(tags=["카탈로그"])
ChannelId = Annotated[int, Path(ge=1, le=2**63 - 1)]


@router.get("/categories", response_model=list[Category])
def categories(conn: Conn) -> list[dict]:
    return repository.categories(conn)


@router.get("/popular-keywords", response_model=list[PopularKeyword])
def keywords(conn: Conn) -> list[dict]:
    return repository.keywords(conn)


@router.get("/channels", response_model=list[Channel])
def channels(conn: Conn) -> list[dict]:
    return repository.channels(conn)


@router.post("/channels", response_model=ChannelDetail, status_code=201)
def create_channel(
    payload: ChannelInput,
    _account: Annotated[None, Depends(require_admin)],
    conn: Conn,
) -> dict:
    return repository.create_channel(conn, payload.model_dump())


@router.patch("/channels/{channel_id}", response_model=ChannelDetail)
def update_channel(
    channel_id: ChannelId,
    payload: ChannelPatch,
    _account: Annotated[None, Depends(require_admin)],
    conn: Conn,
) -> dict:
    return repository.update_channel(
        conn, channel_id, payload.model_dump(exclude_unset=True)
    )


@router.get("/channels/{channel_id}", response_model=ChannelDetail)
def channel(channel_id: int, conn: Conn) -> dict:
    return repository.channel(conn, channel_id)


@router.post("/channels/{channel_id}/follow", response_model=ChannelDetail)
def follow(channel_id: int, user: CurrentUser, conn: Conn) -> dict:
    return repository.set_follow(conn, channel_id, user.id, True)


@router.delete("/channels/{channel_id}/follow", response_model=ChannelDetail)
def unfollow(channel_id: int, user: CurrentUser, conn: Conn) -> dict:
    return repository.set_follow(conn, channel_id, user.id, False)
