from pydantic import BaseModel


class ProductSearchItem(BaseModel):
    id: int
    product_key: str
    broadcast_key: str
    name: str
    price: int


class ProductSearchPage(BaseModel):
    items: list[ProductSearchItem]
    next_after_id: int | None
