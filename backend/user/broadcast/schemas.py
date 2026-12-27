from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from user.catalog.schemas import Channel, ChannelDetail
from user.product.schemas import Product

BroadcastType = Literal["live", "clip", "replay"]


class Broadcast(BaseModel):
    id: int
    route_key: str
    channel_id: int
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
    started_at: datetime | None
    ended_at: datetime | None
    channel: Channel
    tags: list[str]
    representative_product: Product | None


class BroadcastDetail(Broadcast):
    channel: ChannelDetail
    products: list[Product]
    like_count: int


class Likes(BaseModel):
    like_count: int


class SearchItem(BaseModel):
    id: int
    broadcast_key: str
    broadcast_title: str
    video_title: str
    playback_type: Literal["live", "replay"]


class SearchPage(BaseModel):
    items: list[SearchItem]
    next_after_id: int | None
