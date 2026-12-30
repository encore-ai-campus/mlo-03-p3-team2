"""격리 Spark 세션에서 날짜별 판매 정정을 검증한다."""

from datetime import date, datetime

from gold_batch import sales_metrics
from pyspark.sql import SparkSession


def check_sales(spark: SparkSession) -> None:
    ended = spark.createDataFrame(
        [(1, date(2026, 1, 1)), (2, date(2026, 1, 1))],
        "broadcast_id long, metric_date date",
    )
    orders = spark.createDataFrame(
        [
            (1, "refunded", None),
            (2, "paid", datetime(2026, 2, 5, 3)),
            (3, "pending", None),
        ],
        "order_id long, status string, paid_at timestamp",
    )
    items = spark.createDataFrame(
        [(order, 1, 1000, 10, 2) for order in (1, 2, 3)],
        "order_id long, source_broadcast_id long, list_price_snapshot long, "
        "discount_rate_snapshot long, quantity long",
    )
    dates = spark.createDataFrame(
        [(1, date(2026, 1, 2)), (2, date(2026, 1, 3))],
        "order_id long, metric_date date",
    )
    rows = sales_metrics(orders, items, dates, ended).collect()
    actual = {
        (row.broadcast_id, str(row.metric_date)): (row.sold_quantity, row.sales_amount)
        for row in rows
    }
    assert len(rows) == 5
    assert actual == {
        (1, "2026-01-01"): (0, 0),
        (2, "2026-01-01"): (0, 0),
        (1, "2026-01-02"): (0, 0),
        (1, "2026-01-03"): (0, 0),
        (1, "2026-02-05"): (2, 1800),
    }, actual


if __name__ == "__main__":
    session = SparkSession.builder.appName("Enshora Gold regression").getOrCreate()
    try:
        check_sales(session)
    finally:
        session.stop()
