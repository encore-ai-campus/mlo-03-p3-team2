from pydantic import BaseModel, ConfigDict, Field

from live.schemas import UtcDatetime


class MessageInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=60)


class Message(MessageInput):
    id: int
    broadcast_id: int
    login_id: str
    sent_at: UtcDatetime


class Join(BaseModel):
    access_token: str | None = None
    is_viewer: bool = True
