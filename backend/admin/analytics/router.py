from asyncio import gather
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Path, Response
from starlette.concurrency import run_in_threadpool

from admin.analytics import overview, pipeline, repository
from admin.analytics.schemas import (
    AnalyticsResult,
    BroadcastKey,
    Monitor,
    MonitorInput,
    MonitorPatch,
    Report,
    ReportInput,
    ReportPatch,
)
from admin.auth.router import AdminSettings, CurrentAdmin
from admin.dashboard.router import Page
from admin.db import Conn, Cursor, Limit
from admin.errors import AppError

pipeline_router = APIRouter(prefix="/api/admin/pipeline", tags=["Hadoop·Spark 상태"])
analytics_router = APIRouter(prefix="/api/admin/analytics", tags=["머신러닝 통계"])
MONITORS = "admin_pipeline_monitors"
REPORTS = "admin_analytics_reports"
ItemId = Annotated[int, Path(ge=1, le=2**63 - 1)]


@pipeline_router.get("/overview", response_model=overview.Overview)
def pipeline_overview(
    account: CurrentAdmin, settings: AdminSettings, conn: Conn
) -> overview.Overview:
    return overview.load(settings, conn)


@pipeline_router.get("/status", response_model=list[pipeline.PipelineSource])
async def status(
    account: CurrentAdmin, settings: AdminSettings
) -> list[pipeline.PipelineSource]:
    return await gather(
        run_in_threadpool(
            pipeline.collect, "hdfs", settings.admin_hdfs_url, pipeline.hdfs
        ),
        run_in_threadpool(
            pipeline.collect, "yarn", settings.admin_yarn_url, pipeline.yarn
        ),
        run_in_threadpool(
            pipeline.collect, "spark", settings.admin_spark_history_url, pipeline.spark
        ),
    )


@pipeline_router.get("/monitors", response_model=Page[Monitor])
def monitors(
    account: CurrentAdmin, conn: Conn, after_id: Cursor = 0, limit: Limit = 20
) -> dict:
    return repository.list_saved(conn, MONITORS, after_id, limit)


@pipeline_router.post("/monitors", response_model=Monitor, status_code=201)
def create_monitor(account: CurrentAdmin, conn: Conn, payload: MonitorInput) -> dict:
    return repository.create_saved(conn, MONITORS, payload)


@pipeline_router.get("/monitors/{item_id}", response_model=Monitor)
def monitor(account: CurrentAdmin, conn: Conn, item_id: ItemId) -> dict:
    return repository.get_saved(conn, MONITORS, item_id)


@pipeline_router.patch("/monitors/{item_id}", response_model=Monitor)
def patch_monitor(
    account: CurrentAdmin, conn: Conn, item_id: ItemId, payload: MonitorPatch
) -> dict:
    return repository.patch_saved(conn, MONITORS, item_id, payload, MonitorInput)


@pipeline_router.delete("/monitors/{item_id}", response_model=None, status_code=204)
def delete_monitor(account: CurrentAdmin, conn: Conn, item_id: ItemId) -> Response:
    repository.delete_saved(conn, MONITORS, item_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@analytics_router.get("/reports", response_model=Page[Report])
def reports(
    account: CurrentAdmin, conn: Conn, after_id: Cursor = 0, limit: Limit = 20
) -> dict:
    return repository.list_saved(conn, REPORTS, after_id, limit)


@analytics_router.post("/reports", response_model=Report, status_code=201)
def create_report(account: CurrentAdmin, conn: Conn, payload: ReportInput) -> dict:
    return repository.create_saved(conn, REPORTS, payload)


@analytics_router.get("/reports/{item_id}", response_model=Report)
def report(account: CurrentAdmin, conn: Conn, item_id: ItemId) -> dict:
    return repository.get_saved(conn, REPORTS, item_id)


@analytics_router.patch("/reports/{item_id}", response_model=Report)
def patch_report(
    account: CurrentAdmin, conn: Conn, item_id: ItemId, payload: ReportPatch
) -> dict:
    return repository.patch_saved(conn, REPORTS, item_id, payload, ReportInput)


@analytics_router.delete("/reports/{item_id}", response_model=None, status_code=204)
def delete_report(account: CurrentAdmin, conn: Conn, item_id: ItemId) -> Response:
    repository.delete_saved(conn, REPORTS, item_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@analytics_router.get("/results", response_model=Page[AnalyticsResult])
def results(
    account: CurrentAdmin,
    conn: Conn,
    start_date: date,
    end_date: date,
    broadcast_key: BroadcastKey | None = None,
    after_id: Cursor = 0,
    limit: Limit = 20,
) -> dict:
    if start_date > end_date:
        raise AppError(422, "INVALID_DATE_RANGE", "시작일은 종료일 이하여야 합니다.")
    return repository.results(
        conn, start_date, end_date, broadcast_key, after_id, limit
    )
