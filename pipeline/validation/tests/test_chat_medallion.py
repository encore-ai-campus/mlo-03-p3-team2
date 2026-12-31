import subprocess
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import Mock, patch

import chat_silver
import gold_batch
from kc_electra import InferenceTimeout, KcElectra
from pyspark.sql import SparkSession


class ChatMedallionTest(TestCase):
    def test_stalled_model_is_stopped_and_restarted(self) -> None:
        worker = """
import json
import sys
import time

for line in sys.stdin:
    messages = json.loads(line)
    if messages[0][0] == 2:
        time.sleep(60)
    print(json.dumps([(message_id, "positive") for message_id, _ in messages]))
"""
        popen = subprocess.Popen

        def start_worker(_: list[str], **kwargs: object) -> subprocess.Popen[str]:
            return popen([sys.executable, "-u", "-c", worker], **kwargs)

        model = KcElectra(1, Path.cwd(), startup_timeout=5, response_timeout=0.25)
        with patch("kc_electra.subprocess.Popen", side_effect=start_worker):
            try:
                self.assertEqual(model.classify([(1, "normal")]), ["positive"])
                process = model.process
                with self.assertRaisesRegex(InferenceTimeout, "0.25"):
                    model.classify([(2, "stalled")])
                self.assertIsNotNone(process.poll())
                self.assertIsNone(model.process)
                self.assertEqual(model.classify([(3, "next")]), ["positive"])
                self.assertIsNot(model.process, process)
                model.close()
                model.startup_timeout = 0.25
                with self.assertRaises(InferenceTimeout):
                    model.classify([(2, "stalled at startup")])
                self.assertIsNone(model.process)
            finally:
                model.close()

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
                with (
                    patch.multiple(
                        chat_silver,
                        CHAT_ROOT=f"{root}/bronze",
                        SILVER_ROOT=f"{root}/silver",
                    ),
                    patch.multiple(
                        gold_batch,
                        SILVER_ROOT=f"{root}/silver",
                        CHAT_GOLD_ROOT=f"{root}/gold",
                    ),
                ):
                    self.check_reprocessing(spark)
                    self.check_model_scoring(spark)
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

        days, timed_out = gold_batch.materialize_chat(
            spark, 10, "test-broadcast", None, None
        )
        self.assertIsNotNone(days)
        self.assertFalse(timed_out)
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
        self.assertEqual(
            gold_batch.materialize_chat(spark, 11, "missing", None, None), (None, False)
        )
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

    def check_model_scoring(self, spark: SparkSession) -> None:
        ingest_date = date(2026, 12, 30)
        sent_at = "2026-12-30T14:59:59Z"
        self.write_bronze(
            spark,
            [
                (1, 12, "c", "이전", sent_at, 0, 1, None, None, ingest_date),
                (
                    1,
                    12,
                    "u",
                    "010-1234-5678 좋아요",
                    sent_at,
                    0,
                    2,
                    None,
                    None,
                    ingest_date,
                ),
                (2, 12, "c", "010-1234-5678", sent_at, 0, 3, None, None, ingest_date),
                (3, 12, "d", "삭제", sent_at, 0, 4, None, None, ingest_date),
                (
                    4,
                    12,
                    "c",
                    " ",
                    "2026-12-30T15:00:00Z",
                    0,
                    5,
                    None,
                    None,
                    ingest_date,
                ),
            ],
        )
        classifier = Mock(batch_size=1)
        classifier.classify.return_value = ["positive"]
        days, timed_out = gold_batch.materialize_chat(
            spark, 12, "model-test", None, gold_batch.MODEL_REVISION, classifier
        )
        self.assertFalse(timed_out)
        classifier.classify.assert_called_once_with([(1, "좋아요")])
        expected = [(2, 1, 1, 0, 0), (1, 0, 0, 0, 0)]
        cols = (
            "chat_count",
            "analyzed_chat_count",
            "positive_count",
            "neutral_count",
            "negative_count",
        )
        self.assertEqual(
            list(map(tuple, days.orderBy("metric_date").select(*cols).collect())),
            expected,
        )

        classifier.classify.side_effect = RuntimeError("inference failed")
        with self.assertRaisesRegex(RuntimeError, "inference failed"):
            gold_batch.materialize_chat(
                spark, 12, "model-test", None, gold_batch.MODEL_REVISION, classifier
            )
        stored = (
            spark.read.parquet(gold_batch.CHAT_GOLD_ROOT)
            .where("broadcast_id = 12")
            .orderBy("metric_date")
        )
        self.assertEqual(list(map(tuple, stored.select(*cols).collect())), expected)
        self.assertEqual(stored.first().model_name, gold_batch.MODEL_NAME)
        self.assertEqual(stored.first().model_version, gold_batch.MODEL_REVISION)

        self.write_bronze(
            spark, [(5, 12, "c", "새 채팅", sent_at, 0, 6, None, None, ingest_date)]
        )
        classifier.classify.side_effect = [
            ["negative"],
            InferenceTimeout("test timeout"),
        ]
        days, timed_out = gold_batch.materialize_chat(
            spark, 12, "model-test", None, gold_batch.MODEL_REVISION, classifier
        )
        self.assertTrue(timed_out)
        self.assertEqual(
            list(map(tuple, days.orderBy("metric_date").select(*cols).collect())),
            [(3, None, None, None, None), (1, None, None, None, None)],
        )
        stored = (
            spark.read.parquet(gold_batch.CHAT_GOLD_ROOT)
            .where("broadcast_id = 12")
            .orderBy("metric_date")
        )
        self.assertEqual(
            list(map(tuple, stored.select(*cols).collect())),
            [(3, 1, 1, 0, 0), expected[1]],
        )
        self.assertEqual(stored.first().model_name, gold_batch.MODEL_NAME)
        self.assertEqual(stored.first().model_version, gold_batch.MODEL_REVISION)

    @staticmethod
    def write_bronze(spark: SparkSession, rows: list[tuple]) -> None:
        (
            spark.createDataFrame(rows, chat_silver.CHAT_SCHEMA)
            .write.mode("append")
            .partitionBy("broadcast_id", "ingest_date")
            .parquet(chat_silver.CHAT_ROOT)
        )


if __name__ == "__main__":
    main()
