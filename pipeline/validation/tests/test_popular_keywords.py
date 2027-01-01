import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from pyspark.sql import SparkSession

PIPELINE = Path(__file__).resolve().parents[2]
for folder in ("bronze", "common", "gold"):
    sys.path.insert(0, str(PIPELINE / folder))

from bronze_stream import search_events
from popular_keywords import ranked_keywords


def message(event_id: int, keyword: str, received_at: datetime) -> str:
    return json.dumps(
        {
            "event_id": str(UUID(int=event_id)),
            "keyword": keyword,
            "received_at": received_at.isoformat(),
        }
    )


def test_search_ranking() -> None:
    cutoff = datetime(2026, 12, 31, 15, 30, tzinfo=UTC)
    start = cutoff - timedelta(hours=24)
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("test-popular-keywords")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    try:
        values = [
            message(1, "사과", start),
            message(1, "사과", start + timedelta(seconds=1)),
            message(2, "사과", cutoff - timedelta(microseconds=1)),
            message(3, "오래된", start - timedelta(microseconds=1)),
            message(4, "미래", cutoff),
            message(5, "eel", start),
            message(6, "éel", start),
            message(7, "  " * 41, start),
            "잘못된 Kafka 메시지",
            *[
                message(index + 10, keyword, start)
                for index, keyword in enumerate("abcdefgh")
            ],
        ]
        kafka = spark.createDataFrame([(value,) for value in values], ["value"])
        bronze = search_events(kafka)
        expected = ["eel", "사과", "a", "b", "c", "d", "e", "f"]
        assert ranked_keywords(bronze, cutoff) == expected
        assert ranked_keywords(bronze, cutoff + timedelta(days=2)) == []
    finally:
        spark.stop()
