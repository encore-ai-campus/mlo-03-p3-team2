from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response

from live.auth.dependencies import CurrentUser, OptionalUser, require_admin
from live.db import Conn, Cursor, Keyword, Limit, require_writable
from live.errors import AppError
from live.studio.repository import lock_broadcast

from . import repository
from .crawler_router import LinkBatch, ProductIds, ProductLink, link_products
from .schemas import (
    Broadcast,
    BroadcastCreate,
    BroadcastDetail,
    BroadcastList,
    BroadcastOptions,
    BroadcastType,
    History,
    Likes,
    SearchPage,
    Watch,
)

router = APIRouter(tags=["방송"], prefix="/broadcasts")
Title = Annotated[str, Query(min_length=1, max_length=200, pattern=r"\S")]
Day = Annotated[date, Query(ge=date(2000, 1, 1), le=date(2099, 12, 31))]
legacy_router = APIRouter(prefix="/broadcasts", include_in_schema=False)


def attach_viewer_counts(request: Request, items: list[dict]) -> None:
    for item in items:
        room = request.app.state.rooms.get(item["id"])
        item["viewer_count"] = len(room.viewers) if room else 0


@router.get("", response_model=BroadcastList)
def broadcasts(
    request: Request,
    conn: Conn,
    broadcast_type: Annotated[BroadcastType, Query(alias="type")] = "live",
    category: str | None = None,
    featured: bool | None = None,
    limit: Limit = 20,
    offset: Cursor = 0,
    sort: Literal["views", "latest"] = "views",
) -> dict:
    items = repository.broadcasts(
        conn, broadcast_type, category, featured, limit, offset, sort
    )
    attach_viewer_counts(request, items)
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
def search(
    request: Request,
    conn: Conn,
    q: Keyword,
    after_id: Cursor = 0,
    limit: Limit = 20,
    offset: Cursor = 0,
) -> dict:
    result = repository.search(conn, q, after_id, limit, offset)
    attach_viewer_counts(request, result["items"])
    return result


@router.get("/history", response_model=History)
def history(
    conn: Conn,
    title: Title | None = None,
    start_date: Day | None = None,
    end_date: Day | None = None,
    limit: Limit = 20,
    offset: Cursor = 0,
) -> dict:
    if start_date and end_date and start_date > end_date:
        raise AppError(422, "INVALID_PERIOD", "시작일은 종료일보다 늦을 수 없습니다.")
    return repository.history(conn, title, start_date, end_date, limit, offset)


@router.get("/options", response_model=BroadcastOptions)
def options(conn: Conn) -> dict:
    return repository.options(conn)


@router.get("/{route_key}", response_model=BroadcastDetail)
def detail(route_key: str, conn: Conn) -> dict:
    return repository.detail(conn, route_key)


@router.delete(
    "/{route_key}",
    status_code=204,
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
def remove(route_key: str, conn: Conn) -> None:
    repository.remove(conn, route_key)


@router.post(
    "/{route_key}/products",
    response_model=list[ProductLink],
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
def add_products(route_key: str, payload: ProductIds, conn: Conn) -> list[ProductLink]:
    room = lock_broadcast(conn, route_key)
    if room["ended_at"] is not None:
        raise AppError(
            409, "BROADCAST_ENDED", "종료된 방송에는 상품을 연결할 수 없습니다."
        )
    batch = LinkBatch(broadcast_id=room["id"], product_ids=payload.product_ids)
    return link_products(batch, conn)


@router.get("/{route_key}/likes", response_model=Likes)
def likes(route_key: str, user: OptionalUser, conn: Conn, response: Response) -> dict:
    response.headers["Cache-Control"] = "private, no-store"
    return repository.likes(conn, route_key, user.id if user else None)


@router.post(
    "/{route_key}/likes", response_model=Likes, dependencies=[Depends(require_writable)]
)
def like(route_key: str, user: CurrentUser, conn: Conn) -> dict:
    return repository.toggle_like(conn, route_key, user.id)


@router.post(
    "/{route_key}/watches", status_code=204, dependencies=[Depends(require_writable)]
)
def watch(route_key: str, payload: Watch, conn: Conn) -> None:
    repository.watch(conn, route_key, str(payload.browser_id))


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
