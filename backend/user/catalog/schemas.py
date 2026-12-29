from pydantic import BaseModel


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
