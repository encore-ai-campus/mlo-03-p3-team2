from datetime import datetime

from pydantic import BaseModel, Field


class Quantity(BaseModel):
    quantity: int = Field(ge=1, le=99)


class AddItem(Quantity):
    product_id: int = Field(gt=0)
    source_broadcast_id: int | None = Field(default=None, gt=0)


class CartItem(AddItem):
    name: str
    channel_name: str | None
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


class Order(BaseModel):
    id: int
    order_number: str
    status: str
    shipping_fee: int
    total_amount: int
    created_at: datetime
    items: list[OrderItem]
