"""보안 Bronze 원문을 경보와 연결 기록으로 정제합니다."""

import os
from typing import Any

BRONZE_PATH = os.getenv("HDFS_SECURITY_BRONZE_ROOT", "/bronze/enshora/security")
SILVER_PATH = os.getenv("HDFS_SECURITY_SILVER_ROOT", "/silver/enshora/security")
HAPROXY_IP = os.getenv("HAPROXY_IP", "192.168.0.164")
FASTAPI_IPS = ("192.168.0.167", "192.168.0.168")
LIVE_IP = "192.168.0.173"
NGINX_IPS = ("192.168.0.165", "192.168.0.166")


def classify_service(dst_ip: Any, dst_port: Any) -> Any:
    """목적지 IP와 포트로 서비스 이름을 찾습니다."""
    from pyspark.sql import functions as F

    fastapi = dst_ip.isin(*FASTAPI_IPS)
    live = dst_ip == LIVE_IP
    return (
        F.when(fastapi & (dst_port == 8000), "user")
        .when(fastapi & (dst_port == 8100), "admin")
        .when(fastapi & (dst_port == 8200), "video")
        .when(live & (dst_port == 8000), "live")
        .when(live & (dst_port == 8889), "media")
        .when(dst_ip.isin(*NGINX_IPS) & (dst_port == 80), "frontend")
        .when((dst_ip == HAPROXY_IP) & dst_port.isin(80, 443, 8443), "edge")
        .otherwise("other")
    )


def dedup_bronze(df: Any) -> Any:
    """같은 Kafka 메시지는 가장 늦게 수집한 한 건만 남깁니다."""
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    window = Window.partitionBy("kafka_partition", "kafka_offset").orderBy(
        F.desc("ingested_at")
    )
    ranked = df.withColumn("rn", F.row_number().over(window))
    return ranked.where(F.col("rn") == 1).drop("rn")


def transform_alerts(bronze_df: Any) -> Any:
    """경보에서 탐지 규칙과 대상 서비스를 추출합니다."""
    from pyspark.sql import functions as F
    from pyspark.sql.types import StructType

    alert_schema = StructType()
    alert_schema.add("@timestamp", "string").add("timestamp", "string")
    alert_schema.add("proto", "string")
    alert_schema.add("src_addr", "string").add("src_port", "integer")
    alert_schema.add("dst_addr", "string").add("dst_port", "integer")
    alert_schema.add("gid", "long").add("sid", "long").add("rev", "long")
    alert_schema.add("msg", "string").add("action", "string").add("service", "string")
    alerts = dedup_bronze(bronze_df.where(F.col("log_type") == "alert"))
    alerts = alerts.withColumn("j", F.from_json(F.col("value"), alert_schema))
    event_ts = F.coalesce(
        F.to_timestamp(F.col("j.`@timestamp`")), F.col("kafka_timestamp")
    )
    target = classify_service(F.col("j.dst_addr"), F.col("j.dst_port"))
    return alerts.where(F.col("j.sid").isNotNull()).select(
        *["kafka_partition", "kafka_offset", "sensor"],
        event_ts.alias("event_ts"),
        F.to_date(event_ts).alias("event_date"),
        *["j.proto", "j.src_addr", "j.src_port", "j.dst_addr", "j.dst_port"],
        *["j.gid", "j.sid", "j.rev", "j.msg", "j.action", "j.service"],
        target.alias("target_service"),
    )


def transform_connections(bronze_df: Any) -> Any:
    """멀티캐스트와 링크 로컬 트래픽을 제외하고 연결 방향을 구합니다."""
    from pyspark.sql import functions as F
    from pyspark.sql import types as T

    # Snort의 id.orig_h 등은 점까지 포함한 하나의 키입니다.
    conn_schema = T.StructType(
        [
            T.StructField("@timestamp", T.StringType()),
            T.StructField("ts", T.DoubleType()),
            T.StructField("uid", T.StringType()),
            T.StructField("id.orig_h", T.StringType()),
            T.StructField("id.orig_p", T.IntegerType()),
            T.StructField("id.resp_h", T.StringType()),
            T.StructField("id.resp_p", T.IntegerType()),
            T.StructField("proto", T.StringType()),
            T.StructField("service", T.StringType()),
            T.StructField("duration", T.DoubleType()),
            T.StructField("orig_bytes", T.LongType()),
            T.StructField("resp_bytes", T.LongType()),
            T.StructField("conn_state", T.StringType()),
        ]
    )
    connections = dedup_bronze(bronze_df.where(F.col("log_type") == "conn"))
    connections = connections.withColumn("j", F.from_json(F.col("value"), conn_schema))
    event_ts = F.coalesce(
        F.to_timestamp(F.col("j.`@timestamp`")),
        F.timestamp_seconds(F.col("j.ts").cast("long")),
        F.col("kafka_timestamp"),
    )
    orig_h = F.col("j.`id.orig_h`")
    resp_h = F.col("j.`id.resp_h`")
    resp_p = F.col("j.`id.resp_p`")
    noise = r"(?i)^(fe80:|ff02:|224\.|239\.)"
    connections = connections.where(
        orig_h.isNotNull()
        & resp_h.isNotNull()
        & ~orig_h.rlike(noise)
        & ~resp_h.rlike(noise)
        & (resp_p.isNull() | ~resp_p.isin(5353, 5355))
    )
    direction = (
        F.when(orig_h == HAPROXY_IP, "backend")
        .when(resp_h == HAPROXY_IP, "inbound")
        .otherwise("other")
    )
    return connections.select(
        *["kafka_partition", "kafka_offset", "sensor"],
        event_ts.alias("event_ts"),
        F.to_date(event_ts).alias("event_date"),
        "j.uid",
        orig_h.alias("orig_h"),
        F.col("j.`id.orig_p`").alias("orig_p"),
        resp_h.alias("resp_h"),
        resp_p.alias("resp_p"),
        *["j.proto", "j.service", "j.duration"],
        *["j.orig_bytes", "j.resp_bytes", "j.conn_state"],
        direction.alias("direction"),
        classify_service(resp_h, resp_p).alias("target_service"),
    )


def run() -> None:
    from pyspark.sql import SparkSession

    # ── 1. Spark 세션 생성
    spark = (
        SparkSession.builder.appName("Enshora Security Silver")
        .config("spark.sql.session.timeZone", "Asia/Seoul")
        .getOrCreate()
    )
    try:
        # ── 2. Bronze Parquet 읽기
        bronze = spark.read.parquet(BRONZE_PATH)

        # ── 3. Silver 정제 (alerts / connections)
        alerts = transform_alerts(bronze)
        connections = transform_connections(bronze)

        # ── 4. HDFS Silver Parquet 저장 및 건수 출력
        for name, df in [("alerts", alerts), ("connections", connections)]:
            path = f"{SILVER_PATH}/{name}"
            df.write.mode("overwrite").partitionBy("event_date").parquet(path)
            count = spark.read.parquet(path).count()
            print(f"보안 Silver 저장 완료 | {name} {count:,}건 → {path}")
    finally:
        spark.stop()


if __name__ == "__main__":
    run()
