from datetime import datetime
from typing import Generic, TypeVar

from fastapi import APIRouter
from pydantic import BaseModel

from admin.auth.router import CurrentAdmin
from admin.dashboard import repository
from admin.db import Conn, Cursor, Limit

router = APIRouter(prefix="/api/admin", tags=["관리자 조회"])


class Dashboard(BaseModel):
    product_count: int
    broadcast_count: int
    chat_count: int
    like_count: int
    order_count: int
    paid_order_count: int
    paid_order_amount: int
    last_event_lag_ms: int | None


class Product(BaseModel):
    id: int
    product_key: str
    name: str
    list_price: int
    discount_rate: int
    stock_qty: int


class Broadcast(BaseModel):
    id: int
    route_key: str
    title: str
    started_at: datetime | None
    ended_at: datetime | None


class RealtimeBroadcast(BaseModel):
    id: int
    route_key: str
    title: str
    started_at: datetime
    ended_at: datetime | None
    chat_count: int
    like_count: int
    paid_order_count: int
    sold_quantity: int
    sales_amount: int


class RealtimeBroadcasts(BaseModel):
    items: list[RealtimeBroadcast]


class Order(BaseModel):
    id: int
    order_number: str
    status: str
    total_amount: int
    created_at: datetime
    paid_at: datetime | None


Item = TypeVar("Item")


class Page(BaseModel, Generic[Item]):
    items: list[Item]
    next_after_id: int | None


@router.get("/dashboard", response_model=Dashboard)
def dashboard(account: CurrentAdmin, conn: Conn) -> dict:
    return repository.dashboard(conn)


@router.get("/products", response_model=Page[Product])
def products(
    account: CurrentAdmin, conn: Conn, after_id: Cursor = 0, limit: Limit = 20
) -> dict:
    return repository.products(conn, after_id, limit)


@router.get("/broadcasts", response_model=Page[Broadcast])
def broadcasts(
    account: CurrentAdmin, conn: Conn, after_id: Cursor = 0, limit: Limit = 20
) -> dict:
    return repository.broadcasts(conn, after_id, limit)


@router.get("/broadcasts/realtime", response_model=RealtimeBroadcasts)
def realtime_broadcasts(
    account: CurrentAdmin, conn: Conn, route_key: str | None = None
) -> dict:
    return repository.realtime_broadcasts(conn, route_key)


@router.get("/orders", response_model=Page[Order])
def orders(
    account: CurrentAdmin, conn: Conn, after_id: Cursor = 0, limit: Limit = 20
) -> dict:
    return repository.orders(conn, after_id, limit)
