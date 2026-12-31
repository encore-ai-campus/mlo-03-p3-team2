"""Bronze 채팅으로 방송별 Silver 스냅샷을 만듭니다."""

from __future__ import annotations

import os
from uuid import uuid4

from hdfs import read_parquet_or_empty, replace_chat_partition
from pyspark.sql import Column, DataFrame, SparkSession, Window
from pyspark.sql.functions import (
    coalesce,
    col,
    lit,
    regexp_replace,
    row_number,
    timestamp_micros,
    timestamp_millis,
    timestamp_seconds,
    to_date,
    trim,
    try_to_timestamp,
    when,
)
from pyspark.sql.types import (
    DateType,
    IntegerType,
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

CHAT_ROOT = os.getenv("HDFS_CHAT_BRONZE_ROOT", "/bronze/enshora/chat")
SILVER_ROOT = os.getenv("HDFS_SILVER_ROOT", "/silver/enshora")

CHAT_SCHEMA = StructType(
    [
        StructField("message_id", LongType()),
        StructField("broadcast_id", LongType()),
        StructField("operation", StringType()),
        StructField("body", StringType()),
        StructField("sent_at", StringType()),
        StructField("kafka_partition", IntegerType()),
        StructField("kafka_offset", LongType()),
        StructField("kafka_timestamp", TimestampType()),
        StructField("ingested_at", TimestampType()),
        StructField("ingest_date", DateType()),
    ]
)


def timestamp_value(raw: Column) -> Column:
    numeric = raw.cast("long")
    return (
        when(raw.isNull() | (raw == ""), lit(None).cast("timestamp"))
        .when(raw.rlike(r"^-?\d{16}$"), timestamp_micros(numeric))
        .when(raw.rlike(r"^-?\d{13}$"), timestamp_millis(numeric))
        .when(raw.rlike(r"^-?\d{10}$"), timestamp_seconds(numeric))
        .otherwise(try_to_timestamp(raw))
    )


def latest_entity_events(events: DataFrame, entity_id: Column) -> DataFrame:
    identified = events.withColumn("entity_id", entity_id).where(
        col("entity_id").isNotNull()
    )
    if "value" in identified.columns:
        identified = identified.where(col("value").isNotNull())
    ordered = Window.partitionBy("entity_id").orderBy(
        col("kafka_partition").desc(), col("kafka_offset").desc()
    )
    return (
        identified.withColumn("_rank", row_number().over(ordered))
        .where(col("_rank") == 1)
        .drop("_rank")
    )


def chat_snapshot(chats: DataFrame) -> DataFrame:
    latest = latest_entity_events(chats, col("message_id").cast("string"))
    deleted = coalesce(col("operation") == "d", lit(False))
    known_live = coalesce(col("operation") != "d", lit(False))
    sent_at = timestamp_value(col("sent_at"))
    clean = trim(regexp_replace(col("body"), r"^\s+|\s+$", ""))
    masked = regexp_replace(
        clean,
        r"(?<!\d)(?:(?:\+82|0082)[ .-]?(?:\(0\)[ .-]?)?[1-9]\d?|\(0\d{1,2}\)|0\d{1,2})"
        r"[ .-]?\d{3,4}[ .-]?\d{4}(?!\d)",
        "[전화번호]",
    )
    return latest.select(
        "message_id",
        sent_at.alias("sent_at"),
        to_date(sent_at).alias("metric_date"),
        "ingest_date",
        "kafka_partition",
        "kafka_offset",
        when(known_live, masked).alias("body_clean"),
        deleted.alias("is_deleted"),
        (known_live & sent_at.isNotNull()).alias("is_aggregation_eligible"),
        (known_live & sent_at.isNotNull() & coalesce(clean != "", lit(False))).alias(
            "is_analysis_eligible"
        ),
        when(deleted, "삭제")
        .when(~known_live, "CDC 작업 누락")
        .when(sent_at.isNull(), "발송 시각 오류")
        .when(clean.isNull() | (clean == ""), "본문 없음")
        .otherwise("정상")
        .alias("quality_reason"),
    )


def materialize_chat_silver(spark: SparkSession, broadcast_id: int) -> DataFrame | None:
    partition = f"broadcast_id={broadcast_id}"
    bronze = read_parquet_or_empty(
        spark, f"{CHAT_ROOT}/{partition}", CHAT_SCHEMA, base_path=CHAT_ROOT
    )
    if bronze.isEmpty():
        return None

    jvm = spark.sparkContext._jvm
    conf = spark.sparkContext._jsc.hadoopConfiguration()
    path = jvm.org.apache.hadoop.fs.Path
    silver_root = path(f"{SILVER_ROOT.rstrip('/')}/chat")
    silver_fs = silver_root.getFileSystem(conf)
    if not silver_fs.exists(silver_root):
        silver_fs.mkdirs(
            silver_root, jvm.org.apache.hadoop.fs.permission.FsPermission("700")
        )
    silver_path = path(silver_root, partition)
    silver_stage = path(silver_root, f"._{partition}-{uuid4().hex}")
    try:
        chat_snapshot(bronze).write.parquet(str(silver_stage))
        replace_chat_partition(silver_fs, silver_stage, silver_path)
    finally:
        silver_fs.delete(silver_stage, True)

    silver = spark.read.parquet(str(silver_path))
    for quality in silver.groupBy("quality_reason").count().collect():
        print(f"채팅 Silver 방송 {broadcast_id} 품질 집계: {quality.asDict()}")
    return silver
