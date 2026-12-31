"""Gold SQL 계약과 격리 Spark 세션의 날짜별 판매 집계를 검증한다."""

import re
import sys
from datetime import UTC, date, datetime

from gold_batch import (
    SALES_COLUMNS,
    UPSERT_NO_SENTIMENT_SQL,
    UPSERT_SALES_ONLY_SQL,
    UPSERT_SQL,
    UPSERT_WATCH_ONLY_SQL,
    merge_metrics,
    sales_metrics,
)
from pyspark.sql import SparkSession
from pyspark.sql.functions import lit


def check_upsert_sql() -> None:
    assert SALES_COLUMNS == (
        "sold_quantity",
        "sales_amount",
        "gross_sales_amount",
        "paid_order_count",
        "refund_amount",
        "refunded_order_count",
        "cancelled_order_count",
    )
    activity = ("watch_count", "product_view_count")
    sales_and_counts = (*SALES_COLUMNS, "like_count", *activity)
    for sql, prefix, extra in (
        (
            UPSERT_SQL,
            sales_and_counts,
            (
                "chat_count",
                "gold_updated_at",
                "positive_count",
                "neutral_count",
                "negative_count",
                "analyzed_chat_count",
                "total_chat_count",
                "model_name",
                "model_version",
                "model_run_at",
            ),
        ),
        (
            UPSERT_NO_SENTIMENT_SQL,
            sales_and_counts,
            ("chat_count", "gold_updated_at", "total_chat_count"),
        ),
        (UPSERT_SALES_ONLY_SQL, sales_and_counts, ("gold_updated_at",)),
        (UPSERT_WATCH_ONLY_SQL, activity, ("gold_updated_at",)),
    ):
        match = re.fullmatch(
            r"\s*INSERT INTO admin_analytics_results\s*\(([^)]+)\)\s*"
            r"VALUES\s*\(([^)]+)\)\s*ON DUPLICATE KEY UPDATE\s+(.+)",
            sql.strip(),
            re.DOTALL,
        )
        assert match is not None, sql
        insert, values, update = match.groups()
        updated = (*prefix, *extra)
        columns = ("metric_date", "broadcast_key", *updated)
        assert tuple(map(str.strip, insert.split(","))) == columns, sql
        assert tuple(map(str.strip, values.split(","))) == ("?",) * len(columns), sql
        assert tuple(map(str.strip, update.split(",\n"))) == tuple(
            f"{name} = COALESCE(VALUES({name}), {name})"
            if name in ("like_count", *activity)
            else f"{name} = VALUES({name})"
            for name in updated
        ), sql


def check_sales(spark: SparkSession) -> None:
    ended = spark.createDataFrame(
        [(1, date(2026, 1, 1)), (2, date(2026, 1, 1))],
        "broadcast_id long, metric_date date",
    )
    orders = spark.createDataFrame(
        [
            (1, "refunded", None, None, None),
            (2, "paid", datetime(2026, 2, 5, 3, tzinfo=UTC), None, None),
            (3, "pending", None, None, None),
            # KST 23:59 결제와 다음 날 00:00 환불
            (
                4,
                "refunded",
                datetime(2026, 2, 5, 14, 59, tzinfo=UTC),
                None,
                datetime(2026, 2, 5, 15, tzinfo=UTC),
            ),
            (5, "cancelled", None, datetime(2026, 2, 6, 15, tzinfo=UTC), None),
            (
                6,
                "cancelled",
                datetime(2026, 2, 6, 10, tzinfo=UTC),
                datetime(2026, 2, 7, 15, tzinfo=UTC),
                None,
            ),
        ],
        "order_id long, status string, paid_at timestamp, cancelled_at timestamp, "
        "refunded_at timestamp",
    )
    items = spark.createDataFrame(
        [(order, 1, 1000, 10, 2) for order in range(1, 7)]
        + [
            (4, 1, 1000, 10, 1),
            (4, 2, 1000, 10, 1),
            (5, 1, 1000, 10, 1),
        ],
        "order_id long, source_broadcast_id long, list_price_snapshot long, "
        "discount_rate_snapshot long, quantity long",
    )
    dates = spark.createDataFrame(
        [(1, date(2026, 1, 2)), (2, date(2026, 1, 3))],
        "order_id long, metric_date date",
    )
    sales = sales_metrics(orders, items, dates, ended)
    rows = sales.collect()
    actual = {
        (row.broadcast_id, str(row.metric_date)): tuple(
            row[name] for name in SALES_COLUMNS
        )
        for row in rows
    }
    zero = (0,) * len(SALES_COLUMNS)
    assert len(rows) == 9
    assert actual == {
        (1, "2026-01-01"): zero,
        (2, "2026-01-01"): zero,
        (1, "2026-01-02"): zero,
        (1, "2026-01-03"): zero,
        (1, "2026-02-05"): (2, 1800, 4500, 2, 0, 0, 0),
        (2, "2026-02-05"): (0, 0, 900, 1, 0, 0, 0),
        (1, "2026-02-06"): (0, 0, 0, 0, 2700, 1, 0),
        (2, "2026-02-06"): (0, 0, 0, 0, 900, 1, 0),
        (1, "2026-02-07"): (0, 0, 0, 0, 0, 0, 1),
    }, actual
    for broadcast_id in (1, 2):
        broadcast = [row for row in rows if row.broadcast_id == broadcast_id]
        # 주문 4의 결제 품목 금액은 방송마다 2700원, 900원이다.
        refunded_payment = {1: 2700, 2: 900}[broadcast_id]
        assert sum(
            row.gross_sales_amount for row in broadcast
        ) - refunded_payment == sum(row.sales_amount for row in broadcast)

    chat = spark.createDataFrame(
        [(date(2026, 2, 9), "test", 1, 1)],
        "metric_date date, broadcast_key string, chat_count long, total_chat_count long",
    )
    broadcast_sales = sales.where("broadcast_id = 1").withColumn(
        "broadcast_key", lit("test")
    )
    chat_only = (
        merge_metrics(chat, broadcast_sales, None, None)
        .where("metric_date = DATE '2026-02-09'")
        .first()
    )
    assert chat_only is not None
    assert tuple(chat_only[name] for name in SALES_COLUMNS) == zero


if __name__ == "__main__":
    check_upsert_sql()
    if "--sql-only" not in sys.argv:
        session = (
            SparkSession.builder.appName("Enshora Gold regression")
            .config("spark.sql.session.timeZone", "Asia/Seoul")
            .getOrCreate()
        )
        try:
            check_sales(session)
        finally:
            session.stop()
