from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

ChannelName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
ChannelDescription = Annotated[str, StringConstraints(max_length=500)]
ChannelEmoji = Annotated[str, StringConstraints(max_length=16)]
ChannelImageUrl = Annotated[str, StringConstraints(max_length=2048)]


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
    description: str | None
    avatar_emoji: str | None
    avatar_url: str | None
    banner_url: str | None


class ChannelDetail(Channel):
    follower_count: int


class ChannelInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: ChannelName
    description: ChannelDescription | None = None
    avatar_emoji: ChannelEmoji | None = None
    avatar_url: ChannelImageUrl | None = None
    banner_url: ChannelImageUrl | None = None


class ChannelPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: ChannelName | None = None
    description: ChannelDescription | None = None
    avatar_emoji: ChannelEmoji | None = None
    avatar_url: ChannelImageUrl | None = None
    banner_url: ChannelImageUrl | None = None

    @model_validator(mode="after")
    def validate_patch(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("수정할 항목을 한 개 이상 입력해 주세요.")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("채널 이름은 비워 둘 수 없습니다.")
        return self
