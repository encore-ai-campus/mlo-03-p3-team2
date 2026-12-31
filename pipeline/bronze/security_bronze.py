"""Kafka 보안 로그 원문을 HDFS Bronze에 증분 저장합니다."""

import os
from typing import Any

from topics import SECURITY_NETWORK_TOPIC

KAFKA_BROKERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "192.168.0.180:9092")
TOPIC = os.getenv("KAFKA_SECURITY_TOPIC", SECURITY_NETWORK_TOPIC)
BRONZE_PATH = os.getenv("HDFS_SECURITY_BRONZE_ROOT", "/bronze/enshora/security")
CHECKPOINT_PATH = (
    os.getenv("HDFS_CHECKPOINT_ROOT", "/checkpoints/enshora").rstrip("/")
    + "/security-bronze-v1"
)
STARTING_OFFSETS = os.getenv("KAFKA_STARTING_OFFSETS", "earliest")
TRIGGER_MODE = os.getenv("SECURITY_TRIGGER_MODE", "available-now")
PROCESSING_TIME = os.getenv("SECURITY_PROCESSING_TIME", "1 minute")


def transform_bronze(df: Any) -> Any:
    """원문은 그대로 두고 센서와 로그 유형만 JSON에서 꺼냅니다."""
    from pyspark.sql import functions as F

    value = F.col("value").cast("string")
    sensor = F.get_json_object(value, "$.sensor")
    log_type = F.get_json_object(value, "$.log_type")
    return df.where(value.isNotNull()).select(
        "topic",
        F.col("partition").alias("kafka_partition"),
        F.col("offset").alias("kafka_offset"),
        F.col("timestamp").alias("kafka_timestamp"),
        F.coalesce(sensor, F.lit("unknown")).alias("sensor"),
        F.when(log_type.isin("alert", "conn"), log_type)
        .otherwise("unknown")
        .alias("log_type"),
        value.alias("value"),
        F.current_timestamp().alias("ingested_at"),
        F.current_date().alias("ingest_date"),
    )


def run() -> None:
    from pyspark.sql import SparkSession

    # ── 1. Spark 세션 생성
    spark = (
        SparkSession.builder.appName("Enshora Security Bronze")
        .config("spark.sql.session.timeZone", "Asia/Seoul")
        .getOrCreate()
    )
    try:
        # ── 2. Kafka 스트림 읽기 (stream_kafka.ipynb 방식)
        raw_df = (
            spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", KAFKA_BROKERS)
            .option("subscribe", TOPIC)
            .option("startingOffsets", STARTING_OFFSETS)
            .option("failOnDataLoss", "false")
            .option("groupIdPrefix", "enshora-spark-security-bronze-v1")
            .load()
        )

        # ── 3. Bronze 컬럼 정리
        bronze = transform_bronze(raw_df)

        # ── 4. HDFS Bronze Parquet 저장 (체크포인트 기반 증분)
        writer = (
            bronze.writeStream.format("parquet")
            .outputMode("append")
            .option("path", BRONZE_PATH)
            .option("checkpointLocation", CHECKPOINT_PATH)
            .partitionBy("ingest_date", "log_type")
        )
        if TRIGGER_MODE == "available-now":
            writer = writer.trigger(availableNow=True)
        else:
            writer = writer.trigger(processingTime=PROCESSING_TIME)

        query = writer.start()
        query.awaitTermination()
        print(f"보안 Bronze 저장 완료 | {TOPIC} → {BRONZE_PATH} ({TRIGGER_MODE})")
    finally:
        spark.stop()


if __name__ == "__main__":
    run()
