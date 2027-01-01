from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field

from live.schemas import UtcDatetime


class Product(BaseModel):
    id: int
    model_config = ConfigDict(str_strip_whitespace=True)
    product_key: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    image_url: str | None = Field(default=None, max_length=2048)
    list_price: int = Field(ge=0, le=4294967295)
    discount_rate: int = Field(default=0, ge=0, le=100)
    stock_qty: int = Field(default=0, ge=0, le=4294967295)
    is_free_shipping: bool = True

    @computed_field
    @property
    def sale_price(self) -> int:
        return (self.list_price * (100 - self.discount_rate) + 500) // 1000 * 10


class BroadcastOption(BaseModel):
    id: int
    name: str


class BroadcastOptions(BaseModel):
    categories: list[BroadcastOption]


class BroadcastCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    category_id: int = Field(gt=0)
    thumbnail_url: str | None = Field(default=None, min_length=1, max_length=2048)
    is_recording_enabled: bool = True


BroadcastType = Literal["live", "clip", "replay"]


class Broadcast(BaseModel):
    id: int
    route_key: str
    category_id: int
    category: str
    broadcast_type: BroadcastType
    title: str
    video_title: str | None
    is_featured: bool
    theme_color_primary: str | None
    theme_color_secondary: str | None
    thumbnail_url: str | None
    video_url: str | None
    notice_text: str | None
    duration_sec: int | None
    view_count: int
    started_at: UtcDatetime | None
    ended_at: UtcDatetime | None
    tags: list[str]
    representative_product: Product | None


class BroadcastListItem(Broadcast):
    viewer_count: int


class BroadcastList(BaseModel):
    items: list[BroadcastListItem]


class BroadcastDetail(Broadcast):
    is_recording_enabled: bool
    products: list[Product]
    like_count: int


class HistoryItem(BaseModel):
    id: int
    route_key: str
    title: str
    started_at: UtcDatetime
    ended_at: UtcDatetime | None


class History(BaseModel):
    total: int
    items: list[HistoryItem]


class Watch(BaseModel):
    browser_id: UUID


class LikeInput(BaseModel):
    client_id: str | None = Field(default=None, min_length=1, max_length=64)


class Likes(BaseModel):
    is_liked: bool
    like_count: int


class SearchItem(BroadcastListItem):
    broadcast_key: str
    broadcast_title: str
    video_title: str
    playback_type: Literal["live", "replay"]


class SearchPage(BaseModel):
    items: list[SearchItem]
    next_after_id: int | None
    total_count: int
