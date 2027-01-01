import asyncio
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from starlette.concurrency import run_in_threadpool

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
    LikeInput,
    Likes,
    Product,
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
    is_live: bool = False,
) -> dict:
    items = repository.broadcasts(
        conn, broadcast_type, category, featured, limit, offset, sort, is_live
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
async def add_products(
    route_key: str, payload: ProductIds, request: Request
) -> list[ProductLink]:
    def save() -> tuple[int, list[ProductLink]]:
        with request.app.state.database.connect() as conn:
            room = lock_broadcast(conn, route_key)
            if room["ended_at"] is not None:
                raise AppError(
                    409, "BROADCAST_ENDED", "종료된 방송에는 상품을 연결할 수 없습니다."
                )
            batch = LinkBatch(broadcast_id=room["id"], product_ids=payload.product_ids)
            return room["id"], link_products(batch, conn)

    room_id, links = await run_in_threadpool(save)
    await notify_products(request, room_id)
    return links


@router.delete(
    "/{route_key}/products/{product_id}",
    status_code=204,
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
async def unlink_product(route_key: str, product_id: int, request: Request) -> None:
    await change_product(request, route_key, product_id, is_removal=True)


@router.put(
    "/{route_key}/products/{product_id}/representative",
    status_code=204,
    dependencies=[Depends(require_writable), Depends(require_admin)],
)
async def set_representative(route_key: str, product_id: int, request: Request) -> None:
    await change_product(request, route_key, product_id, is_removal=False)


async def change_product(
    request: Request, route_key: str, product_id: int, is_removal: bool
) -> None:
    def save() -> int | None:
        with request.app.state.database.connect() as conn:
            return repository.change_product(conn, route_key, product_id, is_removal)

    room_id = await run_in_threadpool(save)
    if room_id is not None:
        await notify_products(request, room_id)


async def notify_products(request: Request, room_id: int) -> None:
    def read_products() -> list[dict]:
        item: dict = {"id": room_id}
        with request.app.state.database.connect() as conn:
            repository.attach_products(conn, [item], include_all=True)
        return [
            Product.model_validate(p).model_dump(mode="json") for p in item["products"]
        ]

    room = request.app.state.rooms.get(room_id)
    if room is None:
        return
    async with room.lock:
        if room.clients:
            products = await run_in_threadpool(read_products)
            await room.send_all({"type": "products", "products": products})


@router.get("/{route_key}/likes", response_model=Likes)
def likes(route_key: str, user: OptionalUser, conn: Conn, response: Response) -> dict:
    response.headers["Cache-Control"] = "private, no-store"
    return repository.likes(conn, route_key, user.id if user else None)


@router.post(
    "/{route_key}/likes", response_model=Likes, dependencies=[Depends(require_writable)]
)
async def like(
    route_key: str,
    user: CurrentUser,
    request: Request,
    payload: LikeInput | None = None,
) -> dict:
    def save() -> tuple[int, dict]:
        with request.app.state.database.connect() as conn:
            room_id = repository.broadcast_id(conn, route_key)
            return room_id, repository.toggle_like(conn, room_id, user.id)

    room_id, result = await run_in_threadpool(save)
    room = request.app.state.rooms.get(room_id)
    if room:
        if not result["is_liked"]:
            room.liked_by.pop(user.id, None)
        elif payload and payload.client_id:
            room.liked_by[user.id] = payload.client_id
        asyncio.create_task(room.send_likes(request.app.state.database, room_id))
    return result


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
