from typing import Annotated

from fastapi import APIRouter, Query

from user.auth.dependencies import CurrentUser
from user.db import Conn, Cursor, Keyword, Limit

from . import repository
from .schemas import Broadcast, BroadcastDetail, BroadcastType, Likes, SearchPage

router = APIRouter(tags=["방송"])


@router.get("/broadcasts", response_model=list[Broadcast])
def broadcasts(
    conn: Conn,
    broadcast_type: Annotated[BroadcastType | None, Query(alias="type")] = None,
    category: str | None = None,
    featured: bool | None = None,
    limit: Limit = 20,
    offset: Cursor = 0,
) -> list[dict]:
    return repository.broadcasts(
        conn, broadcast_type, category, featured, limit, offset
    )


@router.get("/broadcasts/{route_key}", response_model=BroadcastDetail)
def detail(route_key: str, conn: Conn) -> dict:
    return repository.detail(conn, route_key)


@router.post("/broadcasts/{route_key}/likes", response_model=Likes)
def like(route_key: str, conn: Conn, user: CurrentUser) -> Likes:
    return Likes(like_count=repository.like(conn, route_key, user.id))


@router.get("/live/broadcasts/search", response_model=SearchPage)
def search(conn: Conn, q: Keyword, after_id: Cursor = 0, limit: Limit = 20) -> dict:
    return repository.search(conn, q, after_id, limit)
