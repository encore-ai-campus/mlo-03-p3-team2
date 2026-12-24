from datetime import datetime

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "video"


class ReplayItem(BaseModel):
    id: int
    broadcast_id: int
    broadcast_key: str
    broadcast_title: str
    title: str
    playback_type: str
    status: str
    video_url: str | None = None
    thumbnail_url: str | None = None
    published_at: datetime | None = None
    duration_ms: int | None = None
    created_at: datetime
    updated_at: datetime


class ShortItem(BaseModel):
    id: int
    short_key: str
    video_url: str
    thumbnail_url: str | None = None
    title: str | None = None
    description: str | None = None
    category: str | None = None
    channel_name: str | None = None
    duration_sec: int | None = None
    views: int = 0
    likes: int = 0
    tags: list[str] = Field(default_factory=list)
    notice: str | None = None
    product_name: str | None = None
    product_price: int | None = None
    product_stock: int | None = None
    product_emoji: str | None = None
    status: str
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
