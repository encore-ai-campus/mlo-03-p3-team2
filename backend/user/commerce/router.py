from fastapi import APIRouter

from user.auth.dependencies import CurrentUser
from user.db import Conn

from . import repository
from .schemas import AddItem, Cart, Order, Quantity

router = APIRouter(tags=["장바구니·주문"])


@router.get("/cart", response_model=Cart)
def cart(conn: Conn, user: CurrentUser) -> Cart:
    return repository.cart(conn, user.id)


@router.post("/cart/items", response_model=Cart)
def add(item: AddItem, conn: Conn, user: CurrentUser) -> Cart:
    return repository.add(conn, user.id, item)


@router.patch("/cart/items/{product_id}", response_model=Cart)
def update(product_id: int, item: Quantity, conn: Conn, user: CurrentUser) -> Cart:
    return repository.change(conn, user.id, product_id, item.quantity)


@router.delete("/cart/items/{product_id}", response_model=Cart)
def remove(product_id: int, conn: Conn, user: CurrentUser) -> Cart:
    return repository.change(conn, user.id, product_id)


@router.post("/orders", response_model=Order, status_code=201)
def checkout(conn: Conn, user: CurrentUser) -> dict:
    return repository.checkout(conn, user.id)


@router.get("/orders", response_model=list[Order])
def orders(conn: Conn, user: CurrentUser) -> list[dict]:
    return repository.orders(conn, user.id)
