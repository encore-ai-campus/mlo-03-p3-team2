"""Kafka 이벤트를 checkpoint 기반으로 HDFS Bronze Parquet에 적재합니다."""

from __future__ import annotations

import argparse
import json
import os

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.functions import (
    coalesce,
    col,
    current_timestamp,
    from_json,
    length,
    to_date,
    udf,
)
from pyspark.sql.types import (
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)
from topics import (
    LIVE_CHAT_TOPIC,
    LIVE_STUDIO_SESSION_TOPIC,
    RAW_TOPICS,
    USER_ORDER_TOPIC,
    USER_SEARCH_EVENT_TOPIC,
)

CHAT_ROW = StructType(
    [
        StructField("id", LongType()),
        StructField("broadcast_id", LongType()),
        StructField("body", StringType()),
        StructField("sent_at", StringType()),
    ]
)
CDC_ENVELOPE = StructType(
    [
        StructField("op", StringType()),
        StructField("before", CHAT_ROW),
        StructField("after", CHAT_ROW),
    ]
)
SEARCH_EVENT = StructType(
    [
        StructField("event_id", StringType()),
        StructField("keyword", StringType()),
        StructField("received_at", TimestampType()),
    ]
)


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("raw", "chat", "search"), required=True)
    parser.add_argument(
        "--bootstrap-servers", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS")
    )
    parser.add_argument("--bronze-root", default=os.getenv("HDFS_BRONZE_ROOT"))
    parser.add_argument("--chat-root", default=os.getenv("HDFS_CHAT_BRONZE_ROOT"))
    parser.add_argument("--search-root", default=os.getenv("HDFS_SEARCH_BRONZE_ROOT"))
    parser.add_argument("--checkpoint-root", default=os.getenv("HDFS_CHECKPOINT_ROOT"))
    parser.add_argument(
        "--starting-offsets", default=os.getenv("KAFKA_STARTING_OFFSETS", "earliest")
    )
    parser.add_argument("--max-offsets-per-trigger", type=int, default=None)
    return parser.parse_args()


def require_settings(args: argparse.Namespace) -> None:
    missing = [
        name
        for name in ("bootstrap_servers", "bronze_root", "checkpoint_root")
        if not getattr(args, name)
    ]
    if missing:
        raise SystemExit(f"필수 설정이 없습니다: {', '.join(missing)}")


def source(spark: SparkSession, args: argparse.Namespace) -> DataFrame:
    topics = {
        "raw": ",".join(RAW_TOPICS),
        "chat": LIVE_CHAT_TOPIC,
        "search": USER_SEARCH_EVENT_TOPIC,
    }
    options = {
        "kafka.bootstrap.servers": args.bootstrap_servers,
        "subscribe": topics[args.mode],
        "startingOffsets": args.starting_offsets,
        "failOnDataLoss": "true",
        "groupIdPrefix": f"enshora-spark-bronze-{args.mode}-v1",
    }
    if args.max_offsets_per_trigger:
        options["maxOffsetsPerTrigger"] = str(args.max_offsets_per_trigger)
    return spark.readStream.format("kafka").options(**options).load()


def raw_events(events: DataFrame) -> DataFrame:
    sensitive_fields = {
        USER_ORDER_TOPIC: ("user_id",),
        LIVE_STUDIO_SESSION_TOPIC: ("operator_user_id",),
    }

    @udf(returnType=StringType())
    def redact_user_id(topic: str | None, value: str | None) -> str | None:
        fields = sensitive_fields.get(topic)
        if not fields or value is None:
            return value
        payload = json.loads(value)
        for image in ("before", "after"):
            if isinstance(payload.get(image), dict):
                for field in fields:
                    payload[image].pop(field, None)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

    return events.select(
        col("topic"),
        col("partition").alias("kafka_partition"),
        col("offset").alias("kafka_offset"),
        col("key").cast("string").alias("message_key"),
        redact_user_id(col("topic"), col("value").cast("string")).alias("value"),
        col("timestamp").alias("kafka_timestamp"),
        current_timestamp().alias("ingested_at"),
        to_date(current_timestamp()).alias("ingest_date"),
    )


def chat_events(events: DataFrame) -> DataFrame:
    decoded = events.withColumn(
        "cdc", from_json(col("value").cast("string"), CDC_ENVELOPE)
    )
    return decoded.select(
        coalesce(col("cdc.after.id"), col("cdc.before.id")).alias("message_id"),
        coalesce(col("cdc.after.broadcast_id"), col("cdc.before.broadcast_id")).alias(
            "broadcast_id"
        ),
        col("cdc.op").alias("operation"),
        coalesce(col("cdc.after.body"), col("cdc.before.body")).alias("body"),
        coalesce(col("cdc.after.sent_at"), col("cdc.before.sent_at")).alias("sent_at"),
        col("partition").alias("kafka_partition"),
        col("offset").alias("kafka_offset"),
        col("timestamp").alias("kafka_timestamp"),
        current_timestamp().alias("ingested_at"),
        to_date(current_timestamp()).alias("ingest_date"),
    ).where(col("broadcast_id").isNotNull() & col("message_id").isNotNull())


def search_events(events: DataFrame) -> DataFrame:
    decoded = events.select(
        from_json(col("value").cast("string"), SEARCH_EVENT).alias("event")
    ).select("event.*")
    return decoded.where(
        col("event_id").rlike(
            r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
        )
        & length("keyword").between(1, 80)
        & col("received_at").isNotNull()
    ).withColumn("event_date", to_date("received_at"))


def main() -> None:
    args = arguments()
    require_settings(args)
    spark = (
        SparkSession.builder.appName(f"Enshora Bronze {args.mode}")
        .config(
            "spark.sql.session.timeZone",
            "UTC" if args.mode == "search" else "Asia/Seoul",
        )
        .getOrCreate()
    )
    try:
        events = source(spark, args)
        if args.mode == "chat":
            frame = chat_events(events)
            output = args.chat_root or f"{args.bronze_root.rstrip('/')}/chat"
            partition_columns = ["broadcast_id", "ingest_date"]
        elif args.mode == "search":
            frame = search_events(events)
            output = args.search_root or f"{args.bronze_root.rstrip('/')}/search-events"
            partition_columns = ["event_date"]
        else:
            frame = raw_events(events)
            output = f"{args.bronze_root.rstrip('/')}/cdc"
            partition_columns = ["topic", "ingest_date"]
        writer = (
            frame.writeStream.format("parquet")
            .outputMode("append")
            .option("path", output)
            .option(
                "checkpointLocation",
                f"{args.checkpoint_root.rstrip('/')}/bronze-{args.mode}-v1",
            )
            .partitionBy(*partition_columns)
        )
        if args.mode == "search":
            writer.trigger(availableNow=True)
        else:
            writer.trigger(processingTime="1 minute")
        writer.start().awaitTermination()
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
