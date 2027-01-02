from typing import Literal
from uuid import uuid4

from sqlalchemy import Connection, text

from user.db import calc_sale_price
from user.errors import AppError

from .schemas import AddItem, Cart, CartItem, TestPaymentInput

SHIPPING_FEE = 3_000
FREE_SHIPPING_MIN_SUBTOTAL = 30_000


def cart(conn: Connection, user_id: int, lock: bool = False) -> Cart:
    sql = """
        SELECT   i.product_id
               , i.source_broadcast_id
               , i.quantity
               , p.name
               , p.image_url
               , p.list_price
               , p.discount_rate
               , p.stock_qty
               , p.is_free_shipping
        FROM     carts c
        JOIN     cart_items i
        ON       i.cart_id = c.id
        JOIN     products p
        ON       p.id      = i.product_id
        WHERE    c.user_id = :user
        ORDER BY i.id
    """
    if lock:
        sql += " FOR UPDATE"
    items = []
    has_paid_shipping = False
    for row in conn.execute(text(sql), {"user": user_id}).mappings():
        if lock and row["quantity"] > row["stock_qty"]:
            raise AppError(409, "INSUFFICIENT_STOCK", "상품 재고가 부족합니다.")
        price = calc_sale_price(row["list_price"], row["discount_rate"])
        has_paid_shipping = has_paid_shipping or not row["is_free_shipping"]
        items.append(
            CartItem(**row, sale_price=price, line_total=price * row["quantity"])
        )
    subtotal = sum(item.line_total for item in items)
    shipping_fee = (
        SHIPPING_FEE
        if has_paid_shipping and subtotal < FREE_SHIPPING_MIN_SUBTOTAL
        else 0
    )
    return Cart(
        items=items,
        subtotal=subtotal,
        shipping_fee=shipping_fee,
        total_amount=subtotal + shipping_fee,
    )


def add(conn: Connection, user_id: int, item: AddItem) -> Cart:
    if (
        item.source_broadcast_id is not None
        and not conn.execute(
            text("""
            SELECT   1
            FROM     broadcast_catalog
            WHERE    id         = :id
            AND      is_deleted = 0
        """),
            {"id": item.source_broadcast_id},
        ).scalar()
    ):
        raise AppError(409, "DATA_CONFLICT", "방송 정보를 확인해 주세요.")
    conn.execute(
        text("""
            INSERT INTO carts (user_id)
            VALUES      (:user)
            ON DUPLICATE KEY UPDATE user_id = :user
        """),
        {"user": user_id},
    )
    conn.execute(
        text("""
            INSERT INTO cart_items (cart_id
                                  , product_id
                                  , source_broadcast_id
                                  , quantity
                                   )
            VALUES      ((SELECT   id
                          FROM     carts
                          WHERE    user_id = :user
                         )
                       , :product_id
                       , :source_broadcast_id
                       , :quantity
                        )
            ON DUPLICATE KEY UPDATE
                     quantity            = LEAST(99, quantity + :quantity)
                   , source_broadcast_id = COALESCE(:source_broadcast_id, source_broadcast_id)
        """),
        item.model_dump() | {"user": user_id},
    )
    return cart(conn, user_id)


def change(
    conn: Connection, user_id: int, product_id: int, quantity: int | None = None
) -> Cart:
    sql = (
        "DELETE FROM cart_items"
        if quantity is None
        else """
            UPDATE      cart_items
            SET         quantity = :quantity
        """
    )
    sql += """
        WHERE       cart_id    = (SELECT   id
                                  FROM     carts
                                  WHERE    user_id = :user
                                 )
        AND         product_id = :product
    """
    conn.execute(
        text(sql), {"user": user_id, "product": product_id, "quantity": quantity}
    )
    return cart(conn, user_id)


def orders(
    conn: Connection, user_id: int, order_id: int | None = None, *, lock: bool = False
) -> list[dict]:
    sql = """
        SELECT   *
        FROM     orders
        WHERE    user_id = :user
        AND      (:id IS NULL OR id = :id)
        ORDER BY id DESC
        """
    params = {"user": user_id, "id": order_id}
    lock_clause = " FOR UPDATE" if lock else ""
    records = [
        dict(row) for row in conn.execute(text(sql + lock_clause), params).mappings()
    ]
    by_id = {order["id"]: order for order in records}
    for order in records:
        order["items"] = []
    sql = """
        SELECT   i.*
        FROM     order_items i
        JOIN     orders o
        ON       o.id      = i.order_id
        WHERE    o.user_id = :user
        AND      (:id IS NULL OR o.id = :id)
        ORDER BY i.id
        """
    for item in conn.execute(text(sql + lock_clause), params).mappings():
        by_id[item["order_id"]]["items"].append(dict(item))
    return records


def checkout(
    conn: Connection, user_id: int, payment: TestPaymentInput | None = None
) -> dict:
    cart_id = conn.execute(
        text("""
            SELECT   id
            FROM     carts
            WHERE    user_id = :user
            FOR UPDATE
        """),
        {"user": user_id},
    ).scalar()
    if payment:
        order_id, is_new = start_test_payment(conn, user_id, payment)
        if not is_new:
            return orders(conn, user_id, order_id, lock=True)[0]

    current = cart(conn, user_id, lock=True)
    if not current.items:
        raise AppError(400, "EMPTY_CART", "장바구니가 비어 있습니다.")
    if payment:
        if payment.total_amount != current.total_amount:
            raise AppError(
                409, "PAYMENT_AMOUNT_CHANGED", "장바구니 결제 금액이 변경되었습니다."
            )
        conn.execute(
            text("""
                UPDATE   products
                SET      stock_qty = stock_qty - :quantity
                WHERE    id        = :product_id
            """),
            [
                {"product_id": item.product_id, "quantity": item.quantity}
                for item in current.items
            ],
        )
        conn.execute(
            text("""
                UPDATE   orders
                SET      status            = 'paid'
                       , paid_at           = CURRENT_TIMESTAMP(6)
                       , shipping_fee      = :fee
                       , is_stock_deducted = 1
                WHERE    id                = :order_id
            """),
            {"order_id": order_id, "fee": current.shipping_fee},
        )
    else:
        order_id = conn.execute(
            text("""
                INSERT INTO orders (order_number
                                  , user_id
                                  , shipping_fee
                                  , total_amount
                                   )
                VALUES      (:number
                           , :user
                           , :fee
                           , :total
                            )
            """),
            {
                "number": uuid4().hex,
                "user": user_id,
                "fee": current.shipping_fee,
                "total": current.total_amount,
            },
        ).lastrowid
    conn.execute(
        text("""
            INSERT INTO order_items (order_id
                                   , product_id
                                   , source_broadcast_id
                                   , product_name_snapshot
                                   , list_price_snapshot
                                   , discount_rate_snapshot
                                   , quantity
                                    )
            VALUES      (:order_id
                       , :product_id
                       , :source_broadcast_id
                       , :name
                       , :list_price
                       , :discount_rate
                       , :quantity
                        )
        """),
        [item.model_dump() | {"order_id": order_id} for item in current.items],
    )
    conn.execute(
        text(
            """
            DELETE FROM cart_items
            WHERE       cart_id = :cart_id
            """
        ),
        {"cart_id": cart_id},
    )
    return orders(conn, user_id, order_id)[0]


def start_test_payment(
    conn: Connection, user_id: int, payment: TestPaymentInput
) -> tuple[int, bool]:
    # 주문을 먼저 삽입해 결제 요청 ID를 확보한다. 결제 실패 시 함께 롤백한다.
    number = uuid4().hex
    params = {
        "number": number,
        "user": user_id,
        "amount": payment.total_amount,
        "request_id": str(payment.request_id),
    }
    conn.execute(
        text("""
            INSERT INTO orders (order_number
                              , user_id
                              , total_amount
                              , payment_kind
                              , payment_request_id
                               )
            VALUES      (:number
                       , :user
                       , :amount
                       , 'test'
                       , :request_id
                        )
            ON DUPLICATE KEY UPDATE order_number = orders.order_number
        """),
        params,
    )
    order = conn.execute(
        text("""
            SELECT   id
                   , order_number
                   , total_amount
            FROM     orders
            WHERE    user_id            = :user
            AND      payment_request_id = :request_id
            FOR UPDATE
        """),
        params,
    ).one()
    if order.total_amount != payment.total_amount:
        raise AppError(409, "PAYMENT_REQUEST_CONFLICT", "결제 요청을 확인해 주세요.")
    return order.id, order.order_number == number


def change_order_status(
    conn: Connection,
    user_id: int,
    order_id: int,
    status: Literal["cancelled", "refunded"],
) -> dict:
    changed = conn.execute(
        text("""
            UPDATE   orders
            SET      status       = :status
                   , cancelled_at = CASE WHEN :status = 'cancelled' THEN CURRENT_TIMESTAMP(6) ELSE cancelled_at END
                   , refunded_at  = CASE WHEN :status = 'refunded'  THEN CURRENT_TIMESTAMP(6) ELSE refunded_at  END
            WHERE    id           = :order_id
            AND      user_id      = :user
            AND      ((:status = 'cancelled' AND status = 'pending')
                  OR  (:status = 'refunded'  AND status = 'paid' AND payment_kind = 'test'))
        """),
        {"order_id": order_id, "user": user_id, "status": status},
    )
    result = orders(conn, user_id, order_id, lock=True)
    if not result:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    order = result[0]
    if order["status"] != status or (
        status == "refunded" and order["payment_kind"] != "test"
    ):
        raise AppError(
            409, "ORDER_STATUS_CONFLICT", "현재 주문 상태에서 처리할 수 없습니다."
        )
    if changed.rowcount == 1 and status == "refunded" and order["is_stock_deducted"]:
        conn.execute(
            text("""
                UPDATE   products
                SET      stock_qty = stock_qty + :quantity
                WHERE    id        = :product_id
            """),
            [
                {"product_id": item["product_id"], "quantity": item["quantity"]}
                for item in order["items"]
            ],
        )
    return order
