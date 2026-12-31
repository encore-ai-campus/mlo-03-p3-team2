from datetime import date
from pathlib import Path
from sys import argv
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import gold_batch
from pyspark.sql import Row, SparkSession


class UnifiedGoldTest(TestCase):
    def test_publish_and_resume_from_parquet(self) -> None:
        spark = (
            SparkSession.builder.appName("Enshora unified Gold regression")
            .config("spark.sql.session.timeZone", "Asia/Seoul")
            .config("spark.sql.shuffle.partitions", "2")
            .getOrCreate()
        )
        spark.sparkContext.setLogLevel("WARN")
        try:
            with TemporaryDirectory() as directory:
                root = TEST_ROOT or Path(directory).as_uri()
                with patch.object(gold_batch, "ANALYTICS_GOLD_ROOT", f"{root}/gold"):
                    self.check_publish_and_resume(spark)
        finally:
            spark.stop()

    def check_publish_and_resume(self, spark: SparkSession) -> None:
        both, chat_only, sales_only = (date(2026, 12, day) for day in (28, 29, 30))
        chat = spark.createDataFrame(
            [(both, "test", 2, 2), (chat_only, "test", 0, 0)],
            "metric_date date, broadcast_key string, chat_count long, total_chat_count long",
        )
        sales = spark.createDataFrame(
            [(10, both, *([1] * 7)), (10, sales_only, *([3] * 7))],
            "broadcast_id long, metric_date date, "
            + ", ".join(f"{name} long" for name in gold_batch.SALES_COLUMNS),
        )
        ended = spark.createDataFrame(
            [(10, True, sales_only)],
            "broadcast_id long, recent boolean, metric_date date",
        )
        likes = spark.createDataFrame([(10, 0)], "broadcast_id long, like_count long")
        with (
            patch.dict("os.environ", {"END_GRACE_MINUTES": "0", "REPROCESS_DAYS": "2"}),
            patch.object(gold_batch, "read_ended_broadcasts", return_value=ended),
            patch.object(gold_batch, "read_broadcast_keys", return_value={10: "test"}),
            patch.object(gold_batch, "read_silver", return_value=likes),
            patch.object(gold_batch, "sales_metrics", return_value=sales),
            patch.object(gold_batch, "materialize_chat", return_value=chat),
            patch.object(gold_batch, "load_lexicon", return_value=(None, None)),
            patch.object(gold_batch, "jdbc_upsert") as jdbc,
        ):
            with (
                patch.object(gold_batch, "publish_gold", side_effect=OSError("HDFS")),
                self.assertRaisesRegex(OSError, "HDFS"),
            ):
                gold_batch.run_batch(spark, preview=False)
            jdbc.assert_not_called()

            jdbc.side_effect = [0, 2, OSError("DB")]
            with self.assertRaisesRegex(OSError, "DB"):
                gold_batch.run_batch(spark, preview=False)
            failed_calls = jdbc.call_args_list
            pending = gold_batch.pending_gold(spark, "")
            self.assertIsNotNone(pending)
            rows = {
                row.metric_date: row
                for row in gold_batch.read_gold(spark, pending).collect()
            }
            self.assertEqual(set(rows), {both, chat_only, sales_only})
            self.assertEqual(
                (rows[both].chat_count, rows[both].gross_sales_amount), (2, 1)
            )
            self.assertEqual(
                (rows[chat_only].chat_count, rows[chat_only].sales_amount), (0, 0)
            )
            self.assertIsNone(rows[chat_only].positive_count)
            self.assertIsNone(rows[sales_only].chat_count)
            self.assertEqual(rows[sales_only].refunded_order_count, 3)
            self.assertEqual(rows[sales_only].like_count, 0)
            self.assertIsNone(rows[both].like_count)
            self.assertEqual(rows[sales_only].load_mode, "sales_only")

            jdbc.reset_mock()
            jdbc.side_effect = [0, 2, 1]
            gold_batch.load_gold(
                spark, gold_batch.pending_gold(spark, pending.getName()), preview=False
            )
            self.assertEqual(jdbc.call_args_list, failed_calls)
            self.assertIsNone(gold_batch.pending_gold(spark, ""))
            with self.assertRaisesRegex(ValueError, "GOLD_REPLAY_RUN_ID"):
                gold_batch.pending_gold(spark, pending.getName())

            jdbc.reset_mock()
            gold_batch.run_batch(spark, preview=True)
            jdbc.assert_not_called()
            self.assertIsNone(gold_batch.pending_gold(spark, ""))

            duplicate = Row(metric_date=sales_only, broadcast_key="test")
            with self.assertRaisesRegex(ValueError, "중복"):
                gold_batch.publish_gold(
                    spark, {"sales_only": [duplicate, duplicate]}, False
                )


TEST_ROOT = ""
if __name__ == "__main__":
    if len(argv) > 1 and argv[1].startswith("/test/"):
        TEST_ROOT = argv.pop(1)
    main()
