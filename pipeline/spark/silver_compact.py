"""CDC Bronze에서 분석에 필요한 최신 entity 상태를 Silver Parquet으로 만듭니다."""

from __future__ import annotations

import os

from pyspark.sql import Column, DataFrame, SparkSession, Window
from pyspark.sql.functions import (
    coalesce,
    col,
    get_json_object,
    lit,
    row_number,
    timestamp_micros,
    timestamp_millis,
    timestamp_seconds,
    to_date,
    to_timestamp,
    when,
)
from pyspark.sql.functions import max as spark_max
from pyspark.sql.functions import sum as spark_sum
from pyspark.sql.types import (
    DateType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)
from topics import (
    LIVE_BROADCAST_TOPIC,
    LIVE_LIKE_TOPIC,
    LIVE_STUDIO_SESSION_TOPIC,
    LIVE_WATCH_TOPIC,
    USER_ORDER_ITEM_TOPIC,
    USER_ORDER_TOPIC,
    USER_PRODUCT_VIEW_TOPIC,
    VIDEO_ASSET_TOPIC,
)

CDC_ROOT = os.getenv("HDFS_BRONZE_ROOT", "/bronze/enshora") + "/cdc"
SILVER_ROOT = os.getenv("HDFS_SILVER_ROOT", "/silver/enshora")
CDC_SCHEMA = StructType(
    [
        StructField("topic", StringType()),
        StructField("kafka_partition", IntegerType()),
        StructField("kafka_offset", LongType()),
        StructField("message_key", StringType()),
        StructField("value", StringType()),
        StructField("kafka_timestamp", TimestampType()),
        StructField("ingested_at", TimestampType()),
        StructField("ingest_date", DateType()),
    ]
)


def value(name: str, source: str = "after") -> Column:
    return get_json_object(col("value"), f"$.{source}.{name}")


def timestamp_value(name: str, source: str = "after") -> Column:
    raw = value(name, source)
    numeric = raw.cast("long")
    return (
        when(raw.isNull() | (raw == ""), lit(None).cast("timestamp"))
        .when(raw.rlike(r"^-?\d{16}$"), timestamp_micros(numeric))
        .when(raw.rlike(r"^-?\d{13}$"), timestamp_millis(numeric))
        .when(raw.rlike(r"^-?\d{10}$"), timestamp_seconds(numeric))
        .otherwise(to_timestamp(raw))
    )


def latest(events: DataFrame, topic: str) -> DataFrame:
    selected = events.where((col("topic") == topic) & col("value").isNotNull())
    entity_id = coalesce(
        value("id"),
        value("id", "before"),
        get_json_object(col("message_key"), "$.id"),
    )
    selected = selected.withColumn("entity_id", entity_id).where(
        col("entity_id").isNotNull()
    )
    ordering = Window.partitionBy("entity_id").orderBy(
        col("kafka_partition").desc(), col("kafka_offset").desc()
    )
    return (
        selected.withColumn("_rank", row_number().over(ordering))
        .where(col("_rank") == 1)
        .where(get_json_object(col("value"), "$.op") != "d")
        .drop("_rank")
    )


def like_counts(events: DataFrame, ended: DataFrame) -> DataFrame:
    likes = events.where((col("topic") == LIVE_LIKE_TOPIC) & col("value").isNotNull())
    for key in ("broadcast_id", "user_id"):
        likes = likes.withColumn(
            key, coalesce(value(key), value(key, "before")).cast("long")
        )
    ordering = Window.partitionBy("broadcast_id", "user_id").orderBy(
        col("kafka_offset").desc()
    )
    return (
        likes.dropna(subset=["broadcast_id", "user_id"])
        .join(ended, "broadcast_id")
        .where(
            timestamp_millis(
                get_json_object(col("value"), "$.source.ts_ms").cast("long")
            )
            <= col("ended_at")
        )
        .withColumn("_rank", row_number().over(ordering))
        .where(col("_rank") == 1)
        .groupBy("broadcast_id")
        .agg(
            spark_sum(
                when(get_json_object(col("value"), "$.op") == "d", 0).otherwise(1)
            ).alias("like_count")
        )
    )


def watch_events(events: DataFrame) -> DataFrame:
    # 운영 CDC 등록 시험에서 사용했던 ID입니다(037 ROLLOUT).
    excluded_ids = [
        int(item)
        for item in os.getenv("WATCH_EXCLUDED_IDS", "1").split(",")
        if item.strip()
    ]
    watches = (
        events.where(
            (col("topic") == LIVE_WATCH_TOPIC)
            & (get_json_object(col("value"), "$.op") == "c")
        )
        .select(
            value("id").cast("long").alias("watch_id"),
            value("broadcast_id").cast("long").alias("broadcast_id"),
            timestamp_micros(value("watched_at").cast("long")).alias("watched_at"),
            "kafka_partition",
            "kafka_offset",
        )
        .dropna()
        .where(~col("watch_id").isin(excluded_ids))
    )
    ordering = Window.partitionBy("watch_id").orderBy("kafka_partition", "kafka_offset")
    return (
        watches.withColumn("_rank", row_number().over(ordering))
        .where(col("_rank") == 1)
        .select("watch_id", "broadcast_id", "watched_at")
    )


def product_view_events(events: DataFrame) -> DataFrame:
    return (
        events.where(
            (col("topic") == USER_PRODUCT_VIEW_TOPIC)
            & (get_json_object(col("value"), "$.op") == "c")
        )
        .select(
            value("view_id").alias("view_id"),
            value("broadcast_id").cast("long").alias("broadcast_id"),
            timestamp_micros(value("created_at").cast("long")).alias("viewed_at"),
        )
        .dropna()
        .dropDuplicates(["view_id"])
    )


def compact(
    events: DataFrame,
    topic: str,
    entity_id: str,
    output_name: str,
    columns: list[Column],
) -> None:
    latest_events = latest(events, topic)
    frame = latest_events.select(value("id").cast("long").alias(entity_id), *columns)
    output = f"{SILVER_ROOT.rstrip('/')}/{output_name}"
    frame.write.mode("overwrite").parquet(output)
    print(f"Silver {entity_id} 최신 상태를 {output}에 반영했습니다.")


def main() -> None:
    spark = (
        SparkSession.builder.appName("Enshora Silver CDC compaction")
        .config("spark.sql.session.timeZone", "Asia/Seoul")
        .getOrCreate()
    )
    try:
        events = spark.read.schema(CDC_SCHEMA).parquet(CDC_ROOT)
        watch_events(events).write.mode("overwrite").parquet(
            f"{SILVER_ROOT.rstrip('/')}/broadcast_watches"
        )
        product_view_events(events).write.mode("overwrite").parquet(
            f"{SILVER_ROOT.rstrip('/')}/product_views"
        )
        ended = (
            latest(events, LIVE_STUDIO_SESSION_TOPIC)
            .where(value("stream_status") == "ended")
            .groupBy(value("broadcast_id").cast("long").alias("broadcast_id"))
            .agg(spark_max(timestamp_value("ended_at")).alias("ended_at"))
        )
        like_counts(events, ended).write.mode("overwrite").parquet(
            f"{SILVER_ROOT.rstrip('/')}/broadcast_likes"
        )
        compact(
            events,
            LIVE_BROADCAST_TOPIC,
            "broadcast_id",
            "broadcasts",
            [
                value("route_key").alias("route_key"),
                value("title").alias("title"),
                value("broadcast_type").alias("broadcast_type"),
                timestamp_value("started_at").alias("started_at"),
                timestamp_value("ended_at").alias("ended_at"),
            ],
        )
        compact(
            events,
            LIVE_STUDIO_SESSION_TOPIC,
            "session_id",
            "studio_sessions",
            [
                value("broadcast_id").cast("long").alias("broadcast_id"),
                value("stream_status").alias("stream_status"),
                timestamp_value("started_at").alias("started_at"),
                timestamp_value("ended_at").alias("ended_at"),
            ],
        )
        compact(
            events,
            USER_ORDER_TOPIC,
            "order_id",
            "orders",
            [
                value("status").alias("status"),
                timestamp_value("paid_at").alias("paid_at"),
                timestamp_value("cancelled_at").alias("cancelled_at"),
                timestamp_value("refunded_at").alias("refunded_at"),
                value("total_amount").cast("long").alias("total_amount"),
            ],
        )
        # 환불로 paid_at이 지워져도 이전 결제일을 재집계한다.
        order_events = events.where(col("topic") == USER_ORDER_TOPIC)
        payment_dates = [
            order_events.select(
                value("id", image).cast("long").alias("order_id"),
                to_date(timestamp_value("paid_at", image)).alias("metric_date"),
            )
            for image in ("before", "after")
        ]
        payment_dates[0].union(payment_dates[1]).dropna().distinct().write.mode(
            "overwrite"
        ).parquet(f"{SILVER_ROOT.rstrip('/')}/payment_dates")
        compact(
            events,
            USER_ORDER_ITEM_TOPIC,
            "item_id",
            "order_items",
            [
                value("order_id").cast("long").alias("order_id"),
                value("source_broadcast_id").cast("long").alias("source_broadcast_id"),
                value("list_price_snapshot").cast("long").alias("list_price_snapshot"),
                value("discount_rate_snapshot")
                .cast("long")
                .alias("discount_rate_snapshot"),
                value("quantity").cast("long").alias("quantity"),
            ],
        )
        compact(
            events,
            VIDEO_ASSET_TOPIC,
            "asset_id",
            "video_assets",
            [
                value("broadcast_id").cast("long").alias("broadcast_id"),
                value("asset_type").alias("asset_type"),
                value("status").alias("status"),
            ],
        )
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
