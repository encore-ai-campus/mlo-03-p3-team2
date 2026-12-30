from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from live.auth.dependencies import CurrentUser, OptionalUser, require_admin
from live.db import Conn, Cursor, Keyword, Limit, require_writable

from . import repository
from .schemas import (
    Broadcast,
    BroadcastCreate,
    BroadcastDetail,
    BroadcastList,
    BroadcastOptions,
    BroadcastType,
    Likes,
    SearchPage,
)

router = APIRouter(tags=["방송"], prefix="/broadcasts")
legacy_router = APIRouter(prefix="/broadcasts", include_in_schema=False)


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


@router.get("/options", response_model=BroadcastOptions)
def options(conn: Conn) -> dict:
    return repository.options(conn)


@router.get("/{route_key}", response_model=BroadcastDetail)
def detail(route_key: str, conn: Conn) -> dict:
    return repository.detail(conn, route_key)


@router.get("/{route_key}/likes", response_model=Likes)
def likes(route_key: str, user: OptionalUser, conn: Conn, response: Response) -> dict:
    response.headers["Cache-Control"] = "private, no-store"
    return repository.likes(conn, route_key, user.id if user else None)


@router.post(
    "/{route_key}/likes", response_model=Likes, dependencies=[Depends(require_writable)]
)
def like(route_key: str, user: CurrentUser, conn: Conn) -> dict:
    return repository.toggle_like(conn, route_key, user.id)


@legacy_router.get("", response_model=list[Broadcast])
def legacy_broadcasts(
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


legacy_router.add_api_route(
    "/{route_key}", detail, methods=["GET"], response_model=BroadcastDetail
)
legacy_router.add_api_route(
    "/{route_key}/likes",
    like,
    methods=["POST"],
    response_model=Likes,
    dependencies=[Depends(require_writable)],
)
