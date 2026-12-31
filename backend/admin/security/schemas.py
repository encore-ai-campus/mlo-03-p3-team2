from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator


def as_utc(value: datetime | str) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


UtcTime = Annotated[datetime, BeforeValidator(as_utc)]
StageKey = Literal["snort", "fluent_bit", "kafka", "spark_gold"]
Status = Literal["healthy", "degraded", "unknown"]


class Stage(BaseModel):
    key: StageKey
    label: str
    status: Status
    detail: str


class PipelineStatus(BaseModel):
    overall: Status
    stages: list[Stage]


class Period(BaseModel):
    start_date: date
    end_date: date


class Summary(BaseModel):
    posture: Literal["unknown", "warning", "normal"]
    total_alerts: int
    active_sids: int
    external_clients: int
    multi_port_clients: int
    total_connections: int


class Counts(BaseModel):
    alert_count: int
    conn_count: int
    total_bytes: int


class Hourly(Counts):
    event_date: date
    hour_kst: int
    target_service: str


class Service(Counts):
    target_service: str


class Seen(BaseModel):
    first_seen_at: UtcTime
    last_seen_at: UtcTime


class Sid(Seen):
    sid: int
    msg: str
    target_service: str
    alert_count: int


class InboundClient(Seen):
    orig_h: str
    conn_count: int
    distinct_ports: int
    orig_bytes: int
    resp_bytes: int
    # Gold에는 유입 IP별 경보 수가 없다.
    alert_count: int | None = None


class Overview(BaseModel):
    checked_at: UtcTime
    gold_updated_at: UtcTime | None
    is_stale: bool
    has_data: bool
    period: Period
    summary: Summary
    hourly: list[Hourly]
    services: list[Service]
    sids: list[Sid]
    inbound_clients: list[InboundClient]
    pipeline_status: PipelineStatus
