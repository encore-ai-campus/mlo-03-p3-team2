from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

ProductKeyword = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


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
