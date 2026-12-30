from fastapi import APIRouter, Request

from user.auth.dependencies import CurrentUser
from user.db import Conn
from user.errors import AppError

from . import repository
from .schemas import AddItem, Cart, Order, Quantity, TestPaymentInput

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


@router.post("/orders/test-payments", response_model=Order, status_code=201)
def test_payment(
    payment: TestPaymentInput, conn: Conn, user: CurrentUser, request: Request
) -> dict:
    if not request.app.state.settings.test_payment_enabled:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return repository.checkout(conn, user.id, payment)


@router.post("/orders/{order_id}/cancellations", response_model=Order)
def cancel_order(order_id: int, conn: Conn, user: CurrentUser) -> dict:
    return repository.change_order_status(conn, user.id, order_id, "cancelled")


@router.post("/orders/{order_id}/refunds", response_model=Order)
def refund_order(order_id: int, conn: Conn, user: CurrentUser) -> dict:
    return repository.change_order_status(conn, user.id, order_id, "refunded")


@router.get("/orders", response_model=list[Order])
def orders(conn: Conn, user: CurrentUser) -> list[dict]:
    return repository.orders(conn, user.id)
