import json
from datetime import UTC, date, datetime
from pathlib import Path
from sys import argv
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import Mock, patch
from uuid import UUID

import gold_batch
from pyspark.sql import Row, SparkSession
from pyspark.sql.functions import lit
from silver_compact import product_view_events, watch_events
from topics import LIVE_WATCH_TOPIC, USER_PRODUCT_VIEW_TOPIC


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
        watch_only = date(2026, 12, 27)
        events = [
            ("c", 1, "2026-12-27T14:59:59"),
            ("c", 2, "2026-12-27T14:59:59"),
            ("c", 2, "2026-12-27T14:59:59"),
            ("d", 2, "2026-12-27T14:59:59"),
            ("c", 3, "2026-12-27T15:00:00"),
            ("c", 4, "2026-12-31T15:00:00"),
        ]
        bronze = spark.createDataFrame(
            [
                (
                    LIVE_WATCH_TOPIC,
                    0,
                    offset,
                    json.dumps(
                        {
                            "op": op,
                            "after": {
                                "id": id_,
                                "broadcast_id": 10,
                                "watched_at": int(
                                    datetime.fromisoformat(at)
                                    .replace(tzinfo=UTC)
                                    .timestamp()
                                )
                                * 1_000_000,
                            },
                        }
                    ),
                )
                for offset, (op, id_, at) in enumerate(events)
            ],
            "topic string, kafka_partition int, kafka_offset long, value string",
        )
        watches = watch_events(bronze)
        view_only = date(2027, 1, 1)
        first_view = ("c", 1, 10, "2026-12-27T14:59:59")
        view_events = [
            first_view,
            first_view,
            ("d", 2, 10, "2026-12-27T14:59:59"),
            ("c", 3, 10, "2026-12-27T15:00:00"),
            ("c", 4, 10, "2026-12-30T01:00:00"),
            ("c", 5, 10, "2026-12-31T15:00:00"),
            ("c", 6, 11, "2027-01-01T15:00:00"),
        ]
        views = product_view_events(
            spark.createDataFrame(
                [
                    (
                        USER_PRODUCT_VIEW_TOPIC,
                        json.dumps(
                            {
                                "op": op,
                                "after": {
                                    "view_id": str(UUID(int=id_)),
                                    "broadcast_id": broadcast_id,
                                    "created_at": int(
                                        datetime.fromisoformat(at)
                                        .replace(tzinfo=UTC)
                                        .timestamp()
                                    )
                                    * 1_000_000,
                                },
                            }
                        ),
                    )
                    for op, id_, broadcast_id, at in view_events
                ],
                "topic string, value string",
            )
        )
        ended = spark.createDataFrame(
            [(10, True, sales_only, datetime(2026, 12, 30, tzinfo=UTC))],
            "broadcast_id long, recent boolean, metric_date date, ended_at timestamp",
        )
        self.assertEqual(
            gold_batch.daily_product_views(views, ended)
            .where("broadcast_id = 11")
            .count(),
            0,
        )
        likes = spark.createDataFrame([(10, 0)], "broadcast_id long, like_count long")
        silver = {"broadcast_watches": watches, "product_views": views}
        with (
            patch.dict("os.environ", {"END_GRACE_MINUTES": "0", "REPROCESS_DAYS": "2"}),
            patch.object(gold_batch, "read_ended_broadcasts", return_value=ended),
            patch.object(gold_batch, "read_broadcast_keys", return_value={10: "test"}),
            patch.object(
                gold_batch,
                "read_silver",
                side_effect=lambda _, name: silver.get(name, likes),
            ),
            patch.object(gold_batch, "sales_metrics", return_value=sales),
            patch.object(gold_batch, "materialize_chat", return_value=(chat, False)),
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
            published_rows = gold_batch.read_gold(spark, pending).collect()
            rows = {row.metric_date: row for row in published_rows}
            self.assertEqual(len(published_rows), 5)
            self.assertEqual(
                set(rows), {both, chat_only, sales_only, watch_only, view_only}
            )
            self.assertEqual(
                (rows[both].chat_count, rows[both].gross_sales_amount), (2, 1)
            )
            self.assertEqual(
                (rows[chat_only].chat_count, rows[chat_only].sales_amount), (0, 0)
            )
            self.assertEqual(rows[both].watch_count, 1)
            self.assertEqual(rows[both].product_view_count, 1)
            self.assertEqual(rows[watch_only].watch_count, 1)
            self.assertEqual(rows[watch_only].product_view_count, 1)
            self.assertEqual(rows[watch_only].load_mode, "watch_only")
            self.assertIsNone(rows[watch_only].gross_sales_amount)
            self.assertEqual(rows[view_only].product_view_count, 1)
            self.assertEqual(rows[view_only].load_mode, "watch_only")
            self.assertIsNone(rows[view_only].watch_count)
            self.assertIsNone(rows[chat_only].watch_count)
            self.assertIsNone(rows[chat_only].product_view_count)
            self.assertIsNone(rows[chat_only].positive_count)
            self.assertIsNone(rows[sales_only].chat_count)
            self.assertEqual(rows[sales_only].refunded_order_count, 3)
            self.assertEqual(rows[sales_only].product_view_count, 1)
            self.assertEqual(rows[sales_only].like_count, 0)
            self.assertIsNone(rows[both].like_count)
            self.assertEqual(rows[sales_only].load_mode, "sales_only")

            jdbc.reset_mock()
            jdbc.side_effect = [0, 2, 1, 2]
            gold_batch.load_gold(
                spark, gold_batch.pending_gold(spark, pending.getName()), preview=False
            )
            self.assertEqual(jdbc.call_args_list[:3], failed_calls)
            self.assertEqual(jdbc.call_args_list[3].args[3], "watch_only")
            self.assertIsNone(gold_batch.pending_gold(spark, ""))
            with self.assertRaisesRegex(ValueError, "GOLD_REPLAY_RUN_ID"):
                gold_batch.pending_gold(spark, pending.getName())

            jdbc.reset_mock()
            gold_batch.run_batch(spark, preview=True)
            jdbc.assert_not_called()
            self.assertIsNone(gold_batch.pending_gold(spark, ""))

            scored = spark.createDataFrame(
                [(both, "scored", 1, 1, 0, 1, 0, 1)],
                "metric_date date, broadcast_key string, chat_count long, "
                "total_chat_count long, positive_count long, neutral_count long, "
                "negative_count long, analyzed_chat_count long",
            )
            mixed_ended = ended.unionByName(
                ended.withColumn("broadcast_id", ended.broadcast_id + 1)
            )
            timed_out = chat.withColumns(
                {
                    name: lit(None).cast("long")
                    for name in gold_batch.SENTIMENT_COUNT_COLUMNS
                }
            )
            mixed_sales = sales.unionByName(
                sales.withColumn("broadcast_id", sales.broadcast_id + 1)
            )
            jdbc.side_effect = None
            jdbc.return_value = 0
            with (
                patch.object(
                    gold_batch, "read_ended_broadcasts", return_value=mixed_ended
                ),
                patch.object(
                    gold_batch,
                    "read_broadcast_keys",
                    return_value={10: "test", 11: "scored"},
                ),
                patch.object(gold_batch, "sales_metrics", return_value=mixed_sales),
                patch.object(
                    gold_batch,
                    "materialize_chat",
                    side_effect=lambda _, broadcast_id, *_args: (
                        (timed_out, True) if broadcast_id == 10 else (scored, False)
                    ),
                ),
            ):
                gold_batch.build_gold(spark, preview=False, classifier=Mock())
            loaded = {
                (row.broadcast_key, row.metric_date): (mode, row)
                for (_, rows, _, mode), _ in jdbc.call_args_list
                for row in rows
            }
            mode, row = loaded["test", both]
            self.assertEqual(
                (mode, row.chat_count, row.sales_amount, row.watch_count),
                ("no_sentiment", 2, 1, 1),
            )
            self.assertIsNone(row.analyzed_chat_count)
            mode, row = loaded["scored", both]
            self.assertEqual(
                (mode, row.chat_count, row.sales_amount, row.neutral_count),
                ("full", 1, 1, 1),
            )
            self.assertEqual(row.model_name, gold_batch.MODEL_NAME)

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
