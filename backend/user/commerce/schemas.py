from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class Quantity(BaseModel):
    quantity: int = Field(ge=1, le=99)


class AddItem(Quantity):
    product_id: int = Field(gt=0)
    source_broadcast_id: int | None = Field(default=None, gt=0)


class CartItem(AddItem):
    name: str
    image_url: str | None
    list_price: int
    discount_rate: int
    sale_price: int
    line_total: int


class Cart(BaseModel):
    items: list[CartItem]
    subtotal: int
    shipping_fee: int = 0
    total_amount: int


class OrderItem(AddItem):
    product_name_snapshot: str
    list_price_snapshot: int
    discount_rate_snapshot: int


class TestPaymentInput(BaseModel):
    request_id: UUID
    total_amount: int = Field(ge=0, le=2**32 - 1)


class Order(BaseModel):
    id: int
    order_number: str
    status: str
    shipping_fee: int
    total_amount: int
    created_at: datetime
    paid_at: datetime | None = None
    cancelled_at: datetime | None = None
    refunded_at: datetime | None = None
    payment_kind: str | None = None
    items: list[OrderItem]
