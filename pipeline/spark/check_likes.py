"""종료 방송 좋아요 집계의 Spark 회귀 검증."""

import json
from datetime import UTC, datetime

from pyspark.sql import SparkSession
from silver_compact import LIVE_LIKE_TOPIC, like_counts


def check_likes(spark: SparkSession) -> None:
    ended = spark.createDataFrame(
        [(number, datetime.fromtimestamp(10, UTC)) for number in (1, 2, 3)],
        "broadcast_id long, ended_at timestamp",
    )

    def event(broadcast: int, user: int, offset: int, op: str, ms: int = 5000) -> tuple:
        image = {"broadcast_id": broadcast, "user_id": user, "tap_count": 1}
        body = {
            "source": {"ts_ms": ms},
            "op": op,
            "before": image if op == "d" else None,
            "after": None if op == "d" else image,
        }
        return LIVE_LIKE_TOPIC, offset, json.dumps(body)

    duplicate = event(1, 1, 1, "c")
    events = spark.createDataFrame(
        [
            duplicate,
            duplicate,
            event(1, 1, 8, "d"),
            event(1, 2, 2, "c"),
            event(1, 2, 9, "d", 11000),
            event(2, 3, 3, "c"),
            event(2, 3, 4, "d"),
            event(2, 4, 5, "c"),
            event(2, 4, 6, "d"),
            event(2, 4, 7, "c"),
            event(2, 4, 10, "d"),
            (LIVE_LIKE_TOPIC, 11, None),
        ],
        "topic string, kafka_offset long, value string",
    )
    result = {
        row.broadcast_id: row.like_count for row in like_counts(events, ended).collect()
    }
    assert result == {1: 1, 2: 0}, result


if __name__ == "__main__":
    session = (
        SparkSession.builder.master("local[1]")
        .appName("Gold likes regression")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    try:
        check_likes(session)
        print("Gold likes regression passed")
    finally:
        session.stop()
