from datetime import datetime

from pydantic import BaseModel, Field


class SessionUpdate(BaseModel):
    is_muted: bool | None = None
    peak_viewer_connections: int | None = Field(default=None, ge=0, le=4294967295)


class Session(BaseModel):
    id: int
    broadcast_id: int
    stream_status: str
    is_muted: bool
    peak_viewer_connections: int
    started_at: datetime | None
    ended_at: datetime | None
