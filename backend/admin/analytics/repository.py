from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ValidationError
from sqlalchemy import Connection, text

from admin.analytics.schemas import MonitorInput, ReportInput
from admin.db import page
from admin.errors import AppError

# 테이블과 컬럼 이름은 서버의 고정 스키마에서 가져옵니다.
Table = Literal["admin_pipeline_monitors", "admin_analytics_reports"]


def publication(
    conn: Connection, start: datetime | None, end: datetime | None
) -> tuple[datetime | None, int]:
    latest, count = conn.execute(
        text("""
            SELECT   MAX(gold_updated_at)
                   , COUNT(CASE WHEN gold_updated_at BETWEEN :start AND :end THEN 1 END)
            FROM     admin_analytics_results
        """),
        {"start": start, "end": end},
    ).one()
    if isinstance(latest, str):
        latest = datetime.fromisoformat(latest)
    return latest.replace(tzinfo=UTC) if latest else None, count


def list_saved(conn: Connection, table: Table, after_id: int, limit: int) -> dict:
    rows = conn.execute(
        text(f"SELECT * FROM {table} WHERE id > :after_id ORDER BY id LIMIT :take"),
        {"after_id": after_id, "take": limit + 1},
    ).mappings()
    return page([dict(row) for row in rows], limit)


def get_saved(
    conn: Connection, table: Table, item_id: int, *, for_update: bool = False
) -> dict:
    lock = " FOR UPDATE" if for_update and conn.dialect.name != "sqlite" else ""
    row = (
        conn.execute(
            text(f"SELECT * FROM {table} WHERE id = :id{lock}"), {"id": item_id}
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AppError(404, "SAVED_ITEM_NOT_FOUND", "저장 항목을 찾을 수 없습니다.")
    return dict(row)


def create_saved(
    conn: Connection, table: Table, payload: MonitorInput | ReportInput
) -> dict:
    values = payload.model_dump()
    columns = ", ".join(values)
    bindings = ", ".join(f":{field}" for field in values)
    result = conn.execute(
        text(f"INSERT INTO {table} ({columns}) VALUES ({bindings})"), values
    )
    return get_saved(conn, table, int(result.lastrowid))


def patch_saved(
    conn: Connection,
    table: Table,
    item_id: int,
    patch: BaseModel,
    schema: type[MonitorInput] | type[ReportInput],
) -> dict:
    current = get_saved(conn, table, item_id, for_update=True)
    changes = patch.model_dump(exclude_unset=True)
    if not changes:
        return current
    try:
        schema.model_validate(
            {**{key: current[key] for key in schema.model_fields}, **changes}
        )
    except ValidationError as exc:
        raise AppError(
            422, "INVALID_SAVED_ITEM", "항목의 필수값, 유형 또는 기간을 확인해 주세요."
        ) from exc
    assignments = ", ".join(f"{field} = :{field}" for field in changes)
    conn.execute(
        text(
            f"UPDATE {table} SET {assignments}, updated_at = :updated_at WHERE id = :id"
        ),
        {
            "id": item_id,
            "updated_at": datetime.now(UTC).replace(tzinfo=None),
            **changes,
        },
    )
    return get_saved(conn, table, item_id)


def delete_saved(conn: Connection, table: Table, item_id: int) -> None:
    result = conn.execute(text(f"DELETE FROM {table} WHERE id = :id"), {"id": item_id})
    if result.rowcount == 0:
        raise AppError(404, "SAVED_ITEM_NOT_FOUND", "저장 항목을 찾을 수 없습니다.")


def results(
    conn: Connection,
    start_date: date,
    end_date: date,
    broadcast_key: str | None,
    after_id: int,
    limit: int,
) -> dict:
    broadcast_filter = " AND broadcast_key = :broadcast_key" if broadcast_key else ""
    rows = conn.execute(
        text(
            "SELECT id, metric_date, broadcast_key, sold_quantity, sales_amount,"
            " gross_sales_amount, paid_order_count, refund_amount,"
            " refunded_order_count, cancelled_order_count,"
            " chat_count, like_count, watch_count, product_view_count, gold_updated_at,"
            " positive_count, neutral_count, negative_count,"
            " analyzed_chat_count, total_chat_count, model_name, model_version, model_run_at"
            " FROM admin_analytics_results"
            " WHERE metric_date BETWEEN :start_date AND :end_date"
            f" AND id > :after_id{broadcast_filter} ORDER BY id LIMIT :take"
        ),
        {
            "start_date": start_date,
            "end_date": end_date,
            "broadcast_key": broadcast_key,
            "after_id": after_id,
            "take": limit + 1,
        },
    ).mappings()
    return page([dict(row) for row in rows], limit)
