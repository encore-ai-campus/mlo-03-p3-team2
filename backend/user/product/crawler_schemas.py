from typing import Annotated, Generic, Literal, Self, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

Source = Literal["kurly", "cjthemarket", "oasis"]


ImageUrl = Annotated[
    str, Field(pattern=r"^/media/products/crawler/[a-z0-9][a-z0-9._-]{0,199}$")
]


class CrawlerItem(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source_id: str = Field(pattern=r"^[0-9]{1,20}$")


class ProductItem(CrawlerItem):
    name: str = Field(min_length=1, max_length=200)
    list_price: int = Field(strict=True, ge=0, le=4294967295)
    category_code: str = Field(min_length=1, max_length=50)
    image_url: ImageUrl


class ImageItem(CrawlerItem):
    image_url: ImageUrl


Item = TypeVar("Item", bound=CrawlerItem)


class CrawlerBatch(BaseModel, Generic[Item]):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source: Source
    items: list[Item] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def validate_batch(self) -> Self:
        if len({item.source_id for item in self.items}) != len(self.items):
            raise ValueError("한 배치에서 원본 상품 ID는 중복될 수 없습니다.")
        return self


ProductBatch = CrawlerBatch[ProductItem]


class SavedItem(BaseModel):
    source_id: str
    product_id: int


class StoredItem(SavedItem):
    image_url: str | None
    category_code: str | None


class SavedBatch(BaseModel):
    items: list[SavedItem]


class SavedImages(BaseModel):
    matched_count: int
    skipped_count: int
