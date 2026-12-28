from typing import Annotated

from fastapi import APIRouter, Depends, Query

from live.auth.dependencies import CurrentUser, require_admin
from live.db import Conn, Cursor, Keyword, Limit, require_writable

from . import repository
from .schemas import (
    BroadcastCreate,
    BroadcastDetail,
    BroadcastList,
    BroadcastType,
    Likes,
    SearchPage,
)

router = APIRouter(tags=["방송"], prefix="/broadcasts")


@router.get("", response_model=BroadcastList)
def broadcasts(
    conn: Conn,
    broadcast_type: Annotated[BroadcastType, Query(alias="type")] = "live",
    category: str | None = None,
    featured: bool | None = None,
    limit: Limit = 20,
    offset: Cursor = 0,
) -> dict:
    items = repository.broadcasts(
        conn, broadcast_type, category, featured, limit, offset
    )
    return {"items": items}


@router.post(
    "",
    response_model=BroadcastDetail,
    status_code=201,
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
def create(payload: BroadcastCreate, conn: Conn) -> dict:
    return repository.create(conn, payload)


@router.get("/search", response_model=SearchPage)
def search(conn: Conn, q: Keyword, after_id: Cursor = 0, limit: Limit = 20) -> dict:
    return repository.search(conn, q, after_id, limit)


@router.get("/{route_key}", response_model=BroadcastDetail)
def detail(route_key: str, conn: Conn) -> dict:
    return repository.detail(conn, route_key)


@router.post(
    "/{route_key}/likes", response_model=Likes, dependencies=[Depends(require_writable)]
)
def like(route_key: str, user: CurrentUser, conn: Conn) -> Likes:
    return Likes(like_count=repository.like(conn, route_key, user.id))
