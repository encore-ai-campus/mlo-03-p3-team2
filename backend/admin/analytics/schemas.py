from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
BroadcastKey = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]
Source = Literal["hdfs", "yarn", "spark"]
Metric = Literal["all", "sales", "chat", "sentiment"]


class MonitorInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    source: Source
    job_name: Name | None = None
    is_enabled: bool = True

    @model_validator(mode="after")
    def validate_source(self) -> Self:
        if self.job_name is not None and self.source != "spark":
            raise ValueError("작업 이름은 Spark 모니터링에서만 사용할 수 있습니다.")
        return self


class ReportInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    start_date: date
    end_date: date
    broadcast_key: BroadcastKey | None = None
    metric: Metric = "all"

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.start_date > self.end_date:
            raise ValueError("시작일은 종료일 이하여야 합니다.")
        return self


class MonitorPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    source: Source | None = None
    job_name: Name | None = None
    is_enabled: bool | None = None


class ReportPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    start_date: date | None = None
    end_date: date | None = None
    broadcast_key: BroadcastKey | None = None
    metric: Metric | None = None


class Monitor(MonitorInput):
    id: int
    created_at: datetime
    updated_at: datetime


class Report(ReportInput):
    id: int
    created_at: datetime
    updated_at: datetime


class AnalyticsResult(BaseModel):
    id: int
    metric_date: date
    broadcast_key: str
    sold_quantity: int | None
    sales_amount: int | None
    gross_sales_amount: int | None
    paid_order_count: int | None
    refund_amount: int | None
    refunded_order_count: int | None
    cancelled_order_count: int | None
    chat_count: int | None
    like_count: int | None
    watch_count: int | None
    product_view_count: int | None
    gold_updated_at: datetime | None
    positive_count: int | None
    neutral_count: int | None
    negative_count: int | None
    analyzed_chat_count: int | None
    total_chat_count: int | None
    model_name: str | None
    model_version: str | None
    model_run_at: datetime | None
