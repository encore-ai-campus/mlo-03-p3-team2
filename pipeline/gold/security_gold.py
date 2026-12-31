"""보안 Silver 경보와 연결 기록을 시간별·일별로 집계합니다."""

import os
from typing import Any

SILVER_PATH = os.getenv("HDFS_SECURITY_SILVER_ROOT", "/silver/enshora/security")
GOLD_PATH = os.getenv("HDFS_SECURITY_GOLD_ROOT", "/gold/enshora/security")


def make_hourly_summary(alerts_df: Any, conns_df: Any) -> Any:
    """서비스별로 시간대마다 경보 수와 연결 수, 송수신량을 구합니다."""
    from pyspark.sql import functions as F

    alerts = alerts_df.groupBy(
        "event_date", F.hour("event_ts").alias("hour_kst"), "target_service"
    ).agg(F.count("*").alias("alert_count"))

    connections = conns_df.where(F.col("direction").isin("backend", "inbound"))
    connections = connections.groupBy(
        "event_date", F.hour("event_ts").alias("hour_kst"), "target_service"
    ).agg(
        F.count("*").alias("conn_count"),
        F.coalesce(F.sum("orig_bytes"), F.lit(0)).alias("total_orig_bytes"),
        F.coalesce(F.sum("resp_bytes"), F.lit(0)).alias("total_resp_bytes"),
    )

    # 경보나 연결만 있는 시간대도 남기고, 없는 쪽의 값은 0으로 채웁니다.
    keys = ["event_date", "hour_kst", "target_service"]
    return alerts.join(connections, keys, "full_outer").select(
        *keys,
        F.coalesce("alert_count", F.lit(0)).alias("alert_count"),
        F.coalesce("conn_count", F.lit(0)).alias("conn_count"),
        F.coalesce("total_orig_bytes", F.lit(0)).alias("total_orig_bytes"),
        F.coalesce("total_resp_bytes", F.lit(0)).alias("total_resp_bytes"),
    )


def make_sid_daily(alerts_df: Any) -> Any:
    """탐지 규칙과 서비스별로 하루 경보 수와 최초·마지막 탐지 시각을 구합니다."""
    from pyspark.sql import functions as F

    return alerts_df.groupBy("event_date", "sid", "msg", "target_service").agg(
        F.count("*").alias("alert_count"),
        F.min("event_ts").alias("first_seen_at"),
        F.max("event_ts").alias("last_seen_at"),
    )


def make_inbound_clients(conns_df: Any) -> Any:
    """외부에서 접속한 클라이언트 IP별로 하루 연결 기록을 요약합니다."""
    from pyspark.sql import functions as F

    inbound = conns_df.where(F.col("direction") == "inbound")
    return inbound.groupBy("event_date", "orig_h").agg(
        F.count("*").alias("conn_count"),
        F.countDistinct("resp_p").alias("distinct_ports"),
        F.coalesce(F.sum("orig_bytes"), F.lit(0)).alias("total_orig_bytes"),
        F.coalesce(F.sum("resp_bytes"), F.lit(0)).alias("total_resp_bytes"),
        F.min("event_ts").alias("first_seen_at"),
        F.max("event_ts").alias("last_seen_at"),
    )


def run() -> None:
    from pyspark.sql import SparkSession

    # ── 1. Spark 세션 생성
    spark = (
        SparkSession.builder.appName("Enshora Security Gold")
        .config("spark.sql.session.timeZone", "Asia/Seoul")
        .getOrCreate()
    )
    try:
        # ── 2. Silver Parquet 읽기
        alerts = spark.read.parquet(f"{SILVER_PATH}/alerts")
        connections = spark.read.parquet(f"{SILVER_PATH}/connections")

        # ── 3. Gold 지표 집계
        hourly_summary = make_hourly_summary(alerts, connections)
        sid_daily = make_sid_daily(alerts)
        inbound_clients = make_inbound_clients(connections)

        # ── 4. HDFS Gold Parquet 저장 및 건수 출력
        for name, df in [
            ("hourly_summary", hourly_summary),
            ("sid_daily", sid_daily),
            ("inbound_clients", inbound_clients),
        ]:
            path = f"{GOLD_PATH}/{name}"
            df.write.mode("overwrite").parquet(path)
            count = spark.read.parquet(path).count()
            print(f"보안 Gold 저장 완료 | {name} {count:,}건 → {path}")
    finally:
        spark.stop()


if __name__ == "__main__":
    run()
