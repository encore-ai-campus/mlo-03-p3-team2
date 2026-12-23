from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ProductKeyword = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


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


class ProductUpdate(BaseModel):
    """수정 가능한 값 전체를 교체합니다. 설명과 이미지를 비우려면 null을 보냅니다."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=160)
    price: int = Field(ge=0, le=2_147_483_647)
    description: str | None = Field(max_length=5000)
    image_url: str | None = Field(max_length=2048, pattern=r"^(https?://|/)")


class ProductCreate(ProductUpdate):
    product_key: str = Field(min_length=1, max_length=50)
    broadcast_id: int = Field(ge=1, le=9_223_372_036_854_775_807)
    description: str | None = Field(default=None, max_length=5000)
    image_url: str | None = Field(
        default=None, max_length=2048, pattern=r"^(https?://|/)"
    )


class ProductDetail(BaseModel):
    id: int
    product_key: str
    broadcast_id: int
    broadcast_key: str
    broadcast_title: str
    name: str
    price: int
    description: str | None
    image_url: str | None
    created_at: datetime
    updated_at: datetime


class RelatedProduct(BaseModel):
    id: int
    name: str
    price: int
    image_url: str | None


class ProductDetailResponse(ProductDetail):
    related_products: list[RelatedProduct]


class ProductEvent(BaseModel):
    op: Literal["c", "u"]
    before: None = None
    after: ProductDetail


class ProductSearchItem(BaseModel):
    id: int
    product_key: str
    broadcast_key: str
    name: str
    price: int
    image_url: str | None


class ProductSearchPage(BaseModel):
    items: list[ProductSearchItem]
    next_after_id: int | None
    total_count: int


class ProductPage(BaseModel):
    items: list[ProductSearchItem]
    next_after_id: int | None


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


class BroadcastSearchItem(BaseModel):
    id: int
    broadcast_key: str
    broadcast_title: str
    video_title: str
    playback_type: Literal["live", "replay"]


class BroadcastSearchPage(BaseModel):
    items: list[BroadcastSearchItem]
    next_after_id: int | None


class ProductSearchComparisonItem(BaseModel):
    id: int
    name: str
    price: int
    product_key: str | None = None
    broadcast_key: str | None = None
    broadcast_id: int | None = None
    broadcast_title: str | None = None


class ProductSearchComparison(BaseModel):
    database: Literal["MariaDB", "Elasticsearch"]
    search_type: Literal["LIKE", "MATCH"]
    keyword: str
    elapsed_ms: float
    count: int
    results: list[ProductSearchComparisonItem]
