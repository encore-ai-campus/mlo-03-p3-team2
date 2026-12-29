from pydantic import BaseModel, Field

from live.schemas import UtcDatetime


class SessionUpdate(BaseModel):
    is_muted: bool | None = None
    peak_viewer_connections: int | None = Field(default=None, ge=0, le=4294967295)


class Session(BaseModel):
    id: int
    broadcast_id: int
    stream_status: str
    is_muted: bool
    peak_viewer_connections: int
    started_at: UtcDatetime | None
    ended_at: UtcDatetime | None
