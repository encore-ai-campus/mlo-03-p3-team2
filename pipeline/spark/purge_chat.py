"""다시보기 삭제 CDC와 최대 보존기간에 맞춰 HDFS 채팅 파일을 정리합니다."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from pyspark.sql import SparkSession, Window
from pyspark.sql.functions import (
    coalesce,
    col,
    get_json_object,
    lit,
    row_number,
    sum as spark_sum,
    when,
)

from topics import VIDEO_ASSET_TOPIC

CDC_ROOT = os.getenv("HDFS_BRONZE_ROOT", "/bronze/enshora") + "/cdc"
CHAT_ROOT = os.getenv("HDFS_CHAT_BRONZE_ROOT", "/bronze/enshora/chat")


def path_exists(spark: SparkSession, path: str) -> bool:
    jvm = spark.sparkContext._jvm
    target = jvm.org.apache.hadoop.fs.Path(path)
    filesystem = target.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())
    return filesystem.exists(target)


def delete_path(spark: SparkSession, path: str) -> bool:
    jvm = spark.sparkContext._jvm
    target = jvm.org.apache.hadoop.fs.Path(path)
    filesystem = target.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())
    return bool(filesystem.exists(target) and filesystem.delete(target, True))


def replay_deletion_ids(spark: SparkSession) -> list[int]:
    if not path_exists(spark, CDC_ROOT):
        return []
    events = spark.read.parquet(CDC_ROOT).where(
        (col("topic") == VIDEO_ASSET_TOPIC) & col("value").isNotNull()
    )
    entity_id = coalesce(
        get_json_object(col("value"), "$.after.id"),
        get_json_object(col("value"), "$.before.id"),
        get_json_object(col("message_key"), "$.id"),
    )
    latest = events.withColumn("asset_id", entity_id).where(col("asset_id").isNotNull())
    order = Window.partitionBy("asset_id").orderBy(
        col("kafka_partition").desc(), col("kafka_offset").desc()
    )
    latest = (
        latest.withColumn("_rank", row_number().over(order))
        .where(col("_rank") == 1)
        .withColumn(
            "asset_type",
            coalesce(
                get_json_object(col("value"), "$.after.asset_type"),
                get_json_object(col("value"), "$.before.asset_type"),
            ),
        )
        .withColumn(
            "broadcast_id",
            coalesce(
                get_json_object(col("value"), "$.after.broadcast_id"),
                get_json_object(col("value"), "$.before.broadcast_id"),
            ).cast("long"),
        )
        .withColumn(
            "status",
            when(get_json_object(col("value"), "$.op") == "d", lit("deleted")).otherwise(
                get_json_object(col("value"), "$.after.status")
            ),
        )
        .where((col("asset_type") == "replay") & col("broadcast_id").isNotNull())
    )
    grouped = latest.groupBy("broadcast_id").agg(
        spark_sum(when(col("status") != "deleted", 1).otherwise(0)).alias(
            "not_deleted_count"
        )
    )
    return [
        int(row.broadcast_id)
        for row in grouped.where(col("not_deleted_count") == 0)
        .select("broadcast_id")
        .collect()
    ]


def purge_expired_partitions(spark: SparkSession, ttl_days: int) -> int:
    if not path_exists(spark, CHAT_ROOT):
        return 0
    jvm = spark.sparkContext._jvm
    root = jvm.org.apache.hadoop.fs.Path(CHAT_ROOT)
    filesystem = root.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())
    cutoff = datetime.now(ZoneInfo("Asia/Seoul")).date() - timedelta(days=ttl_days)
    removed = 0
    for broadcast_dir in filesystem.listStatus(root):
        if not broadcast_dir.isDirectory():
            continue
        for date_dir in filesystem.listStatus(broadcast_dir.getPath()):
            name = date_dir.getPath().getName()
            if not name.startswith("ingest_date="):
                continue
            try:
                partition_date = date.fromisoformat(name.removeprefix("ingest_date="))
            except ValueError:
                continue
            if partition_date < cutoff and filesystem.delete(date_dir.getPath(), True):
                removed += 1
        if len(filesystem.listStatus(broadcast_dir.getPath())) == 0:
            filesystem.delete(broadcast_dir.getPath(), True)
    return removed


def main() -> None:
    ttl_days = int(os.environ["CHAT_RAW_TTL_DAYS"])
    if ttl_days < 1:
        raise SystemExit("CHAT_RAW_TTL_DAYS는 1 이상이어야 합니다.")
    spark = (
        SparkSession.builder.appName("Enshora chat retention cleanup")
        .config("spark.sql.session.timeZone", "Asia/Seoul")
        .getOrCreate()
    )
    try:
        removed_broadcasts = 0
        for broadcast_id in replay_deletion_ids(spark):
            if delete_path(spark, f"{CHAT_ROOT}/broadcast_id={broadcast_id}"):
                removed_broadcasts += 1
        removed_partitions = purge_expired_partitions(spark, ttl_days)
        print(
            "HDFS 채팅 정리 완료: "
            f"다시보기 삭제 방송 {removed_broadcasts}개, TTL 파티션 {removed_partitions}개"
        )
    finally:
        spark.stop()


if __name__ == "__main__":
    main()

\n