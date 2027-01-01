from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class Category(BaseModel):
    id: int
    code: str
    name: str
    icon_emoji: str
    display_order: int


class PopularKeyword(BaseModel):
    id: int
    keyword: str
    display_order: int


class SearchEventInput(BaseModel):
    event_id: UUID
    keyword: str = Field(min_length=1, max_length=80)

    @field_validator("keyword", mode="before")
    @classmethod
    def normalize_keyword(cls, value: object) -> object:
        if isinstance(value, str):
            return " ".join(value.split()).casefold()
        return value
