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


class Channel(BaseModel):
    id: int
    name: str
    avatar_emoji: str | None
    avatar_url: str | None


class ChannelDetail(Channel):
    follower_count: int
