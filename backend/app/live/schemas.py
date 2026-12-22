from typing import Literal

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
    total_count: int


class ProductPage(BaseModel):
    items: list[ProductSearchItem]
    next_after_id: int | None


class BroadcastSearchItem(BaseModel):
    id: int
    broadcast_key: str
    broadcast_title: str
    video_title: str
    playback_type: Literal["live", "replay"]


class BroadcastSearchPage(BaseModel):
    items: list[BroadcastSearchItem]
    next_after_id: int | None
