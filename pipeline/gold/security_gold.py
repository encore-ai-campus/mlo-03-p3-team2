"""보안 Silver 경보와 연결 기록을 시간별·일별로 집계합니다."""

import os
from datetime import UTC, datetime
from typing import Any

SILVER_PATH = os.getenv("HDFS_SECURITY_SILVER_ROOT", "/silver/enshora/security")
GOLD_PATH = os.getenv("HDFS_SECURITY_GOLD_ROOT", "/gold/enshora/security")
TABLES = (
    (
        "hourly_summary",
        "hourly",
        ("event_date", "hour_kst", "target_service"),
        ("alert_count", "conn_count", "total_orig_bytes", "total_resp_bytes"),
    ),
    (
        "sid_daily",
        "sid_daily",
        ("event_date", "sid", "target_service"),
        ("msg", "alert_count", "first_seen_at", "last_seen_at"),
    ),
    (
        "inbound_clients",
        "inbound_clients",
        ("event_date", "orig_h"),
        (
            "conn_count",
            "distinct_ports",
            "total_orig_bytes",
            "total_resp_bytes",
            "first_seen_at",
            "last_seen_at",
        ),
    ),
)


def regroup_sid_daily(df: Any) -> Any:
    from pyspark.sql import functions as F

    return df.groupBy("event_date", "sid", "target_service").agg(
        F.sum("alert_count").alias("alert_count"),
        F.substring(F.coalesce(F.max("msg"), F.lit("")), 1, 255).alias("msg"),
        F.min("first_seen_at").alias("first_seen_at"),
        F.max("last_seen_at").alias("last_seen_at"),
    )


def upsert_sql(table: str, keys: tuple[str, ...], fields: tuple[str, ...]) -> str:
    columns = (*keys, *fields)
    values = ", ".join("?" for _ in columns)
    updates = ", ".join(f"{field} = VALUES({field})" for field in fields)
    return (
        f"INSERT INTO admin_security_{table} ({', '.join(columns)}) VALUES ({values}) "
        f"ON DUPLICATE KEY UPDATE {updates}"
    )


def credential_password(spark: Any) -> str:
    context = spark.sparkContext
    alias = os.getenv("ADMIN_DB_PASSWORD_ALIAS") or "enshora.admin.db.password"
    providers = context._jvm.org.apache.hadoop.security.alias.CredentialProviderFactory.getProviders(
        context._jsc.hadoopConfiguration()
    )
    for index in range(providers.size()):
        entry = providers.get(index).getCredentialEntry(alias)
        if entry is not None:
            return str(context._jvm.java.lang.String(entry.getCredential()))
    raise RuntimeError("Hadoop CredentialProvider에서 Admin DB 암호를 찾지 못했습니다.")


def write_rows(connection: Any, spark: Any, spec: tuple, run_at: str) -> int:
    from pyspark.sql import functions as F

    name, table, keys, fields = spec
    df = spark.read.parquet(f"{GOLD_PATH}/{name}")
    if name == "sid_daily":
        df = regroup_sid_daily(df)
    for field in ("first_seen_at", "last_seen_at"):
        if field in fields:
            # KST Spark 세션에서 UTC 문자열로 표현합니다.
            df = df.withColumn(
                field,
                F.date_format(
                    F.to_utc_timestamp(F.col(field), "Asia/Seoul"),
                    "yyyy-MM-dd HH:mm:ss.SSSSSS",
                ),
            )
    columns = (*keys, *fields)
    statement = connection.prepareStatement(
        upsert_sql(table, keys, (*fields, "gold_updated_at"))
    )
    count = 0
    try:
        for row in df.select(*columns).toLocalIterator():
            for index, value in enumerate(row, start=1):
                if isinstance(value, int):
                    statement.setLong(index, value)
                else:
                    statement.setString(index, str(value))
            statement.setString(len(columns) + 1, run_at)
            statement.addBatch()
            count += 1
            if count % 1000 == 0:
                statement.executeBatch()
        if count % 1000:
            statement.executeBatch()
    finally:
        statement.close()
    return count


def delete_stale_rows(connection: Any, spark: Any, run_at: str) -> list[int]:
    first_date, last_date = (
        spark.read.parquet(f"{GOLD_PATH}/hourly_summary")
        .selectExpr("min(event_date)", "max(event_date)")
        .first()
    )
    if first_date is None:
        return [0] * len(TABLES)

    counts = []
    for _, table, _, _ in TABLES:
        statement = connection.prepareStatement(
            f"DELETE FROM admin_security_{table} "
            "WHERE event_date BETWEEN ? AND ? AND gold_updated_at < ?"
        )
        try:
            statement.setString(1, str(first_date))
            statement.setString(2, str(last_date))
            statement.setString(3, run_at)
            counts.append(statement.executeUpdate())
        finally:
            statement.close()
    return counts


def jdbc_upsert(spark: Any, url: str, run_at: datetime) -> None:
    user = os.getenv("ADMIN_DB_USER")
    if not user:
        raise RuntimeError("Admin DB 적재에 ADMIN_DB_USER 설정이 필요합니다.")
    jvm = spark.sparkContext._jvm
    password = credential_password(spark)
    jvm.java.lang.Class.forName("org.mariadb.jdbc.Driver")
    connection = jvm.java.sql.DriverManager.getConnection(url, user, password)
    try:
        connection.setAutoCommit(False)
        timestamp = run_at.strftime("%Y-%m-%d %H:%M:%S.%f")
        counts = [write_rows(connection, spark, spec, timestamp) for spec in TABLES]
        deleted = delete_stale_rows(connection, spark, timestamp)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    for (_, table, _, _), count, removed in zip(TABLES, counts, deleted, strict=True):
        print(
            f"보안 Gold DB 적재 완료 | admin_security_{table} "
            f"적재 {count:,}건 · 삭제 {removed:,}건"
        )


def publish(spark: Any, run_at: datetime) -> None:
    url = os.getenv("ADMIN_JDBC_URL")
    if url:
        jdbc_upsert(spark, url, run_at)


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

    run_at = datetime.now(UTC)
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
        publish(spark, run_at)
    finally:
        spark.stop()


if __name__ == "__main__":
    run()
