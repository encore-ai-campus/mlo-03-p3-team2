from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import gold_batch
from pyspark.sql import SparkSession


class ChatMedallionTest(TestCase):
    def test_reprocessing_publishes_one_row_per_day_and_preserves_missing_input(
        self,
    ) -> None:
        spark = (
            SparkSession.builder.master("local[2]")
            .appName("Enshora chat Gold regression")
            .config("spark.sql.session.timeZone", "Asia/Seoul")
            .config("spark.sql.shuffle.partitions", "2")
            .getOrCreate()
        )
        spark.sparkContext.setLogLevel("WARN")
        try:
            with TemporaryDirectory() as directory:
                root = Path(directory).as_uri()
                with patch.multiple(
                    gold_batch,
                    CHAT_ROOT=f"{root}/bronze",
                    SILVER_ROOT=f"{root}/silver",
                    CHAT_GOLD_ROOT=f"{root}/gold",
                ):
                    self.check_reprocessing(spark)
        finally:
            spark.stop()

    def check_reprocessing(self, spark: SparkSession) -> None:
        before_midnight = "2026-12-30T14:59:59Z"
        at_midnight = "2026-12-30T15:00:00Z"
        ingest_date = date(2026, 12, 30)
        events = [
            (1, 10, "c", "이전", before_midnight, 0, 1, None, None, ingest_date),
            (
                1,
                10,
                "u",
                "  010-1234-5678 ㅋㅋ ",
                before_midnight,
                0,
                2,
                None,
                None,
                ingest_date,
            ),
            (2, 10, "c", " ", at_midnight, 0, 3, None, None, ingest_date),
        ]
        self.write_bronze(spark, [*events, events[1]])

        days = gold_batch.materialize_chat(spark, 10, "test-broadcast", None, None)
        self.assertIsNotNone(days)
        self.assertEqual(
            [row.chat_count for row in days.orderBy("metric_date").collect()], [1, 1]
        )
        silver = spark.read.parquet(f"{gold_batch.SILVER_ROOT}/chat/broadcast_id=10")
        self.assertEqual(
            silver.where("message_id = 1").first().body_clean, "[전화번호] ㅋㅋ"
        )
        self.assertFalse(silver.where("message_id = 2").first().is_analysis_eligible)

        self.write_bronze(
            spark,
            [(1, 10, "d", "이전", before_midnight, 0, 4, None, None, ingest_date)],
        )
        for _ in range(2):
            gold_batch.materialize_chat(spark, 10, "test-broadcast", None, None)
        self.assertIsNone(gold_batch.materialize_chat(spark, 11, "missing", None, None))
        stored = (
            spark.read.parquet(gold_batch.CHAT_GOLD_ROOT)
            .orderBy("metric_date")
            .collect()
        )
        self.assertEqual(
            [(row.metric_date, row.chat_count) for row in stored],
            [
                (date(2026, 12, 30), 0),
                (date(2026, 12, 31), 1),
            ],
        )
        self.assertTrue(all(row.analyzed_chat_count is None for row in stored))

    @staticmethod
    def write_bronze(spark: SparkSession, rows: list[tuple]) -> None:
        (
            spark.createDataFrame(rows, gold_batch.CHAT_SCHEMA)
            .write.mode("append")
            .partitionBy("broadcast_id", "ingest_date")
            .parquet(gold_batch.CHAT_ROOT)
        )


if __name__ == "__main__":
    main()
