from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AssetType = Literal["clip", "replay"]
AssetStatus = Literal["processing", "published", "archived", "deleted"]


class AssetCreate(BaseModel):
    route_key: str = Field(max_length=120, pattern=r"^[^/\s]+$")
    asset_type: AssetType
    title: str = Field(max_length=255, pattern=r"\S")
    video_url: str = Field(max_length=500, pattern=r"\S")
    broadcast_id: int | None = Field(default=None, gt=0, le=2**64 - 1)
    status: AssetStatus = "published"
    description: str | None = None
    video_title: str | None = Field(default=None, max_length=255)
    thumbnail_url: str | None = Field(default=None, max_length=500)
    duration_sec: int = Field(default=0, ge=0, le=2**32 - 1)


class Asset(AssetCreate):
    id: int
    broadcast_type: AssetType
    broadcast_key: str | None
    broadcast_title: str | None
    view_count: int
    category_id: int | None
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime
    like_count: int
    category_name: str | None = None


class AssetPage(BaseModel):
    items: list[Asset]
    next_after_id: int | None


class ViewCount(BaseModel):
    view_count: int


class Likes(BaseModel):
    like_count: int
    is_liked: bool
