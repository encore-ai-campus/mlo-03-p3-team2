from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatConnect(BaseModel):
    access_token: str | None = Field(default=None, max_length=4096)


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    body: str = Field(min_length=1, max_length=60)


class ChatMessage(BaseModel):
    type: Literal["message"] = "message"
    login_id: str
    body: str
