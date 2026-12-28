from typing import Annotated, Generic, Literal, Self, TypeVar
from urllib.parse import urlsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

Source = Literal["kurly", "cjthemarket", "oasis"]


def https_image(value: str) -> str:
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or any(c.isspace() for c in value):
        raise ValueError("HTTPS 이미지 주소를 입력해 주세요.")
    return value


ImageUrl = Annotated[str, Field(max_length=2048), AfterValidator(https_image)]


class CrawlerItem(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source_id: str = Field(min_length=1, max_length=50)


class ProductItem(CrawlerItem):
    name: str = Field(min_length=1, max_length=200)
    list_price: int = Field(strict=True, ge=0, le=4294967295)
    image_url: ImageUrl | None = None


class ImageItem(CrawlerItem):
    image_url: ImageUrl


Item = TypeVar("Item", bound=CrawlerItem)


class CrawlerBatch(BaseModel, Generic[Item]):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source: Source
    broadcast_id: int = Field(strict=True, gt=0, le=2**63 - 1)
    items: list[Item] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def validate_batch(self) -> Self:
        if len({item.source_id.casefold() for item in self.items}) != len(self.items):
            raise ValueError("한 배치에서 원본 상품 ID는 중복될 수 없습니다.")
        return self


class ProductBatch(CrawlerBatch[ProductItem]):
    channel_id: int = Field(strict=True, gt=0, le=2**63 - 1)
    thumbnail_url: str | None = Field(default=None, max_length=2048)


class SavedItem(BaseModel):
    source_id: str
    product_id: int


class StoredItem(SavedItem):
    image_url: str | None


class SavedBatch(BaseModel):
    broadcast_id: int
    items: list[SavedItem]


class SavedImages(BaseModel):
    broadcast_id: int
    matched_count: int
    skipped_count: int
