from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class TempShortItem(BaseModel):
    id: str
    video_url: str
    thumbnail_url: str | None = None
    title: str | None = None
    description: str | None = None
    category: str | None = None
    channel_name: str | None = None
    duration_sec: int | None = None
    views: int | None = None
    likes: int | None = None
    tags: list[str] = Field(default_factory=list)
    notice: str | None = None
    product_name: str | None = None
    product_price: int | None = None
    product_stock: int | None = None
    product_emoji: str | None = None


class LiveBroadcastCreate(BaseModel):
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]


class LiveBroadcastCreated(BaseModel):
    id: int
    title: str
    publisher_key: str = Field(description="시그널링에 송출자로 접속할 때 쓰는 키")


class LiveBroadcastItem(BaseModel):
    id: int
    title: str
    started_at: datetime
    viewer_count: int


class LiveBroadcastList(BaseModel):
    items: list[LiveBroadcastItem]
