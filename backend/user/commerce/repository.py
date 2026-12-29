from uuid import uuid4

from sqlalchemy import Connection, text

from user.db import calc_sale_price
from user.errors import AppError

from .schemas import AddItem, Cart, CartItem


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
               , ch.name               AS channel_name
        FROM     carts c
        JOIN     cart_items i
        ON       i.cart_id = c.id
        JOIN     products p
        ON       p.id      = i.product_id
        LEFT JOIN channels ch
        ON       ch.id     = p.channel_id
        WHERE    c.user_id = :user
        ORDER BY i.id
    """
    if lock:
        sql += " FOR UPDATE"
    items = []
    for row in conn.execute(text(sql), {"user": user_id}).mappings():
        if lock and row["quantity"] > row["stock_qty"]:
            raise AppError(409, "INSUFFICIENT_STOCK", "상품 재고가 부족합니다.")
        price = calc_sale_price(row["list_price"], row["discount_rate"])
        items.append(
            CartItem(**row, sale_price=price, line_total=price * row["quantity"])
        )
    subtotal = sum(item.line_total for item in items)
    return Cart(items=items, subtotal=subtotal, total_amount=subtotal)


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


def orders(conn: Connection, user_id: int, order_id: int | None = None) -> list[dict]:
    sql = """
        SELECT   *
        FROM     orders
        WHERE    user_id = :user
        AND      (:id IS NULL OR id = :id)
        ORDER BY id DESC
        """
    params = {"user": user_id, "id": order_id}
    records = [dict(row) for row in conn.execute(text(sql), params).mappings()]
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
    for item in conn.execute(text(sql), params).mappings():
        by_id[item["order_id"]]["items"].append(dict(item))
    return records


def checkout(conn: Connection, user_id: int) -> dict:
    current = cart(conn, user_id, lock=True)
    if not current.items:
        raise AppError(400, "EMPTY_CART", "장바구니가 비어 있습니다.")
    result = conn.execute(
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
    )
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
        [item.model_dump() | {"order_id": result.lastrowid} for item in current.items],
    )
    conn.execute(
        text(
            """
            DELETE FROM cart_items
            WHERE       cart_id = (SELECT   id
                                   FROM     carts
                                   WHERE    user_id = :user
                                  )
            """
        ),
        {"user": user_id},
    )
    return orders(conn, user_id, result.lastrowid)[0]
