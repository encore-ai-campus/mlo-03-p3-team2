from datetime import UTC, date, datetime, timedelta, timezone

from fastapi import APIRouter

from admin.auth.router import AdminSettings, CurrentAdmin
from admin.db import Conn
from admin.errors import AppError
from admin.security import overview, repository
from admin.security.schemas import Overview, Period

router = APIRouter(prefix="/api/admin/security", tags=["보안"])
KST = timezone(timedelta(hours=9))


@router.get("/overview", response_model=Overview)
def security_overview(
    account: CurrentAdmin,
    settings: AdminSettings,
    conn: Conn,
    start_date: date | None = None,
    end_date: date | None = None,
) -> Overview:
    now = datetime.now(UTC)
    end_date = end_date or now.astimezone(KST).date()
    start_date = start_date or end_date
    if not 0 <= (end_date - start_date).days < 90:
        raise AppError(422, "INVALID_DATE_RANGE", "조회 기간은 최대 90일입니다.")

    updated_at = repository.latest_update(conn)
    is_stale = updated_at is None or now - updated_at > timedelta(hours=1)
    data = repository.read_period(conn, start_date, end_date)
    pipeline = overview.pipeline_status(settings)
    posture = "unknown"
    if data["has_data"]:
        if (
            data["summary"]["total_alerts"] > 0
            or is_stale
            or pipeline.overall == "degraded"
        ):
            posture = "warning"
        elif pipeline.overall == "healthy":
            posture = "normal"
    data["summary"]["posture"] = posture
    return Overview(
        checked_at=now,
        gold_updated_at=updated_at,
        is_stale=is_stale,
        period=Period(start_date=start_date, end_date=end_date),
        pipeline_status=pipeline,
        **data,
    )
