"""종료된 방송의 Gold 집계와 KNU 사전 기준선을 Admin DB에 적재합니다."""

from __future__ import annotations

import hashlib
import os
from datetime import UTC, datetime

from knu_lexicon import LexiconTrie
from pyspark.sql import Column, DataFrame, Row, SparkSession, Window
from pyspark.sql.functions import (
    coalesce,
    col,
    count,
    expr,
    floor,
    lit,
    row_number,
    timestamp_micros,
    timestamp_millis,
    timestamp_seconds,
    to_date,
    to_timestamp,
    udf,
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

CHAT_ROOT = os.getenv("HDFS_CHAT_BRONZE_ROOT", "/bronze/enshora/chat")
SILVER_ROOT = os.getenv("HDFS_SILVER_ROOT", "/silver/enshora")
ADMIN_JDBC_URL = os.getenv("ADMIN_JDBC_URL", "")
ADMIN_DB_USER = os.getenv("ADMIN_DB_USER", "")
ADMIN_DB_PASSWORD_ALIAS = os.getenv(
    "ADMIN_DB_PASSWORD_ALIAS", "enshora.admin.db.password"
)
KNU_LEXICON_PATH = os.getenv("KNU_LEXICON_PATH", "").strip()
KNU_POSITIVE_THRESHOLD = int(os.getenv("KNU_POSITIVE_THRESHOLD", "0"))
KNU_NEGATIVE_THRESHOLD = int(os.getenv("KNU_NEGATIVE_THRESHOLD", "0"))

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
SENTIMENT_SCHEMA = StructType(
    [
        StructField("score", LongType()),
        StructField("match_count", LongType()),
        StructField("label", StringType()),
    ]
)

UPSERT_SQL = """
INSERT INTO admin_analytics_results
       (metric_date, broadcast_key, sold_quantity, sales_amount, chat_count
      , gold_updated_at, positive_count, neutral_count, negative_count
      , analyzed_chat_count, total_chat_count, model_name, model_version, model_run_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE
       sold_quantity      = VALUES(sold_quantity)
     , sales_amount       = VALUES(sales_amount)
     , chat_count         = VALUES(chat_count)
     , gold_updated_at    = VALUES(gold_updated_at)
     , positive_count     = VALUES(positive_count)
     , neutral_count      = VALUES(neutral_count)
     , negative_count     = VALUES(negative_count)
     , analyzed_chat_count = VALUES(analyzed_chat_count)
     , total_chat_count   = VALUES(total_chat_count)
     , model_name         = VALUES(model_name)
     , model_version      = VALUES(model_version)
     , model_run_at       = VALUES(model_run_at)
"""
UPSERT_NO_SENTIMENT_SQL = """
INSERT INTO admin_analytics_results
       (metric_date, broadcast_key, sold_quantity, sales_amount, chat_count
      , gold_updated_at, total_chat_count)
VALUES (?, ?, ?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE
       sold_quantity    = VALUES(sold_quantity)
     , sales_amount     = VALUES(sales_amount)
     , chat_count       = VALUES(chat_count)
     , gold_updated_at  = VALUES(gold_updated_at)
     , total_chat_count = VALUES(total_chat_count)
"""
UPSERT_SALES_ONLY_SQL = """
INSERT INTO admin_analytics_results
       (metric_date, broadcast_key, sold_quantity, sales_amount, gold_updated_at)
VALUES (?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE
       sold_quantity   = VALUES(sold_quantity)
     , sales_amount    = VALUES(sales_amount)
     , gold_updated_at = VALUES(gold_updated_at)
"""


def hdfs_exists(spark: SparkSession, path: str) -> bool:
    jvm = spark.sparkContext._jvm
    jpath = jvm.org.apache.hadoop.fs.Path(path)
    filesystem = jpath.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())
    return filesystem.exists(jpath)


def read_parquet_or_empty(
    spark: SparkSession,
    path: str,
    schema: StructType,
    base_path: str | None = None,
) -> DataFrame:
    if not hdfs_exists(spark, path):
        return spark.createDataFrame([], schema)
    reader = spark.read.schema(schema)
    if base_path:
        reader = reader.option("basePath", base_path)
    return reader.parquet(path)


def timestamp_value(raw: Column) -> Column:
    numeric = raw.cast("long")
    return (
        when(raw.isNull() | (raw == ""), lit(None).cast("timestamp"))
        .when(raw.rlike(r"^-?\d{16}$"), timestamp_micros(numeric))
        .when(raw.rlike(r"^-?\d{13}$"), timestamp_millis(numeric))
        .when(raw.rlike(r"^-?\d{10}$"), timestamp_seconds(numeric))
        .otherwise(to_timestamp(raw))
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


def read_silver(spark: SparkSession, name: str) -> DataFrame:
    path = f"{SILVER_ROOT.rstrip('/')}/{name}"
    if not hdfs_exists(spark, path):
        raise RuntimeError(f"Silver snapshot이 없습니다: {path}")
    return spark.read.parquet(path)


def read_ended_broadcasts(
    spark: SparkSession, target_id: int | None = None
) -> DataFrame:
    sessions = read_silver(spark, "studio_sessions")
    grace = int(os.environ["END_GRACE_MINUTES"])
    lookback = int(os.environ["REPROCESS_DAYS"])
    if target_id is not None:
        sessions = sessions.where(col("broadcast_id") == target_id)
    return (
        sessions.where(col("broadcast_id").isNotNull())
        .groupBy("broadcast_id")
        .agg(
            spark_max(when(col("stream_status") == "ended", col("ended_at"))).alias(
                "ended_at"
            ),
            spark_max(when(col("stream_status") == "publishing", 1).otherwise(0)).alias(
                "is_live"
            ),
        )
        .where(col("is_live") == 0)
        .where(
            col("ended_at") <= expr(f"current_timestamp() - INTERVAL {grace} MINUTES")
        )
        .withColumn("metric_date", to_date("ended_at"))
        .withColumn(
            "recent",
            col("ended_at") >= expr(f"current_timestamp() - INTERVAL {lookback} DAYS"),
        )
    )


def read_broadcast_keys(spark: SparkSession) -> dict[int, str]:
    rows = (
        read_silver(spark, "broadcasts")
        .select(col("broadcast_id").alias("id"), "route_key")
        .where(col("id").isNotNull() & col("route_key").isNotNull())
        .collect()
    )
    return {int(row.id): str(row.route_key) for row in rows}


def load_lexicon(spark: SparkSession) -> tuple[LexiconTrie | None, str | None]:
    if not KNU_LEXICON_PATH:
        return None, None
    lines = spark.sparkContext.textFile(KNU_LEXICON_PATH).collect()
    trie = LexiconTrie.from_lines(lines)
    source = "\n".join(lines).encode("utf-8")
    return trie, hashlib.sha256(source).hexdigest()[:16]


def chat_metrics(
    spark: SparkSession,
    broadcast_id: int,
    broadcast_key: str,
    trie: LexiconTrie | None,
) -> DataFrame | None:
    chat_path = f"{CHAT_ROOT}/broadcast_id={broadcast_id}"
    chats = read_parquet_or_empty(spark, chat_path, CHAT_SCHEMA, base_path=CHAT_ROOT)
    if chats.rdd.isEmpty():
        return None
    latest = latest_entity_events(
        chats,
        col("message_id").cast("string"),
    ).where(col("operation") != "d")
    latest = latest.withColumn(
        "sentiment_date", to_date(timestamp_value(col("sent_at")))
    )
    latest = latest.where(col("sentiment_date").isNotNull())
    if trie is not None:
        lexicon = spark.sparkContext.broadcast(trie)

        @udf(returnType=SENTIMENT_SCHEMA)
        def analyze(body: str | None) -> tuple[int, int, str | None]:
            return lexicon.value.score(
                body, KNU_POSITIVE_THRESHOLD, KNU_NEGATIVE_THRESHOLD
            )

        latest = latest.withColumn("sentiment", analyze(col("body")))
        grouped = latest.groupBy("sentiment_date").agg(
            count("message_id").cast("long").alias("chat_count"),
            spark_sum(when(col("sentiment.label") == "positive", 1).otherwise(0))
            .cast("long")
            .alias("positive_count"),
            spark_sum(when(col("sentiment.label") == "neutral", 1).otherwise(0))
            .cast("long")
            .alias("neutral_count"),
            spark_sum(when(col("sentiment.label") == "negative", 1).otherwise(0))
            .cast("long")
            .alias("negative_count"),
            spark_sum(when(col("sentiment.label").isNotNull(), 1).otherwise(0))
            .cast("long")
            .alias("analyzed_chat_count"),
        )
        grouped = grouped.withColumn("total_chat_count", col("chat_count"))
    else:
        grouped = latest.groupBy("sentiment_date").agg(
            count("message_id").cast("long").alias("chat_count")
        )
        for name in (
            "positive_count",
            "neutral_count",
            "negative_count",
            "analyzed_chat_count",
        ):
            grouped = grouped.withColumn(name, lit(None).cast("long"))
        grouped = grouped.withColumn("total_chat_count", col("chat_count"))
    return grouped.select(
        col("sentiment_date").alias("metric_date"),
        lit(broadcast_key).alias("broadcast_key"),
        "chat_count",
        "positive_count",
        "neutral_count",
        "negative_count",
        "analyzed_chat_count",
        "total_chat_count",
    )


def sales_metrics(
    orders: DataFrame, items: DataFrame, payment_dates: DataFrame, ended: DataFrame
) -> DataFrame:
    linked = items.withColumnRenamed("source_broadcast_id", "broadcast_id").join(
        ended.select("broadcast_id"), "broadcast_id"
    )
    lines = linked.join(orders, "order_id").where(
        (col("status") == "paid") & col("paid_at").isNotNull()
    )
    keys = ["broadcast_id", "metric_date"]
    dates = (
        linked.join(payment_dates, "order_id")
        .select(*keys)
        .union(ended.select(*keys))
        .distinct()
    )
    unit_price = (
        floor(
            (col("list_price_snapshot") * (100 - col("discount_rate_snapshot")) + 500)
            / 1000
        )
        * 10
    )
    totals = (
        lines.withColumn("metric_date", to_date(col("paid_at")))
        .withColumn("line_amount", unit_price * col("quantity"))
        .groupBy(*keys)
        .agg(
            spark_sum("quantity").cast("long").alias("sold_quantity"),
            spark_sum("line_amount").cast("long").alias("sales_amount"),
        )
    )
    return dates.join(totals, keys, "full").fillna(
        {"sold_quantity": 0, "sales_amount": 0}
    )


def merge_metrics(
    chat: DataFrame | None,
    sales: DataFrame,
    model_name: str | None,
    model_version: str | None,
) -> DataFrame:
    if chat is None:
        combined = sales
        for name in (
            "chat_count",
            "positive_count",
            "neutral_count",
            "negative_count",
            "analyzed_chat_count",
            "total_chat_count",
        ):
            combined = combined.withColumn(name, lit(None).cast("long"))
    else:
        combined = chat.join(sales, ["metric_date", "broadcast_key"], "full_outer")
    result = (
        combined.withColumn("sold_quantity", coalesce(col("sold_quantity"), lit(0)))
        .withColumn("sales_amount", coalesce(col("sales_amount"), lit(0)))
        .withColumn("chat_count", coalesce(col("chat_count"), lit(0)))
        .withColumn("total_chat_count", coalesce(col("total_chat_count"), lit(0)))
        .withColumn("model_name", lit(model_name).cast("string"))
        .withColumn("model_version", lit(model_version).cast("string"))
    )
    if model_name:
        for name in (
            "positive_count",
            "neutral_count",
            "negative_count",
            "analyzed_chat_count",
        ):
            result = result.withColumn(name, coalesce(col(name), lit(0)))
    return result


def credential_password(spark: SparkSession) -> str:
    conf = spark.sparkContext._jsc.hadoopConfiguration()
    providers = spark.sparkContext._jvm.org.apache.hadoop.security.alias.CredentialProviderFactory.getProviders(
        conf
    )
    for index in range(providers.size()):
        provider = providers.get(index)
        entry = provider.getCredentialEntry(ADMIN_DB_PASSWORD_ALIAS)
        if entry is not None:
            return str(spark.sparkContext._jvm.java.lang.String(entry.getCredential()))
    raise RuntimeError("Hadoop CredentialProvider에서 Admin DB 암호를 찾지 못했습니다.")


def jdbc_upsert(
    spark: SparkSession,
    rows: list[Row],
    run_at_utc: datetime,
    mode: str,
) -> int:
    if not rows:
        return 0
    if not ADMIN_JDBC_URL or not ADMIN_DB_USER:
        raise RuntimeError("ADMIN_JDBC_URL과 ADMIN_DB_USER 설정이 필요합니다.")
    statements = {
        "full": UPSERT_SQL,
        "no_sentiment": UPSERT_NO_SENTIMENT_SQL,
        "sales_only": UPSERT_SALES_ONLY_SQL,
    }
    if mode not in statements:
        raise ValueError(f"지원하지 않는 upsert 모드입니다: {mode}")
    jvm = spark.sparkContext._jvm
    password = credential_password(spark)
    jvm.java.lang.Class.forName("org.mariadb.jdbc.Driver")
    connection = jvm.java.sql.DriverManager.getConnection(
        ADMIN_JDBC_URL, ADMIN_DB_USER, password
    )
    connection.setAutoCommit(False)
    statement = connection.prepareStatement(statements[mode])
    written = 0
    try:
        for row in rows:
            statement.setDate(1, jvm.java.sql.Date.valueOf(str(row.metric_date)))
            statement.setString(2, row.broadcast_key)
            values = [row.sold_quantity, row.sales_amount]
            if mode != "sales_only":
                values.append(row.chat_count)
            for index, value in enumerate(values, start=3):
                if value is None:
                    statement.setNull(index, jvm.java.sql.Types.BIGINT)
                else:
                    statement.setLong(index, int(value))
            timestamp = run_at_utc.strftime("%Y-%m-%d %H:%M:%S.%f")
            timestamp_index = 5 if mode == "sales_only" else 6
            statement.setString(timestamp_index, timestamp)
            if mode == "no_sentiment":
                statement.setLong(7, int(row.total_chat_count or 0))
            elif mode == "full":
                for index, name in (
                    (7, "positive_count"),
                    (8, "neutral_count"),
                    (9, "negative_count"),
                    (10, "analyzed_chat_count"),
                    (11, "total_chat_count"),
                ):
                    value = getattr(row, name)
                    if value is None:
                        statement.setNull(index, jvm.java.sql.Types.BIGINT)
                    else:
                        statement.setLong(index, int(value))
                for index, value in ((12, row.model_name), (13, row.model_version)):
                    if value is None:
                        statement.setNull(index, jvm.java.sql.Types.VARCHAR)
                    else:
                        statement.setString(index, value)
                if row.model_name is None:
                    statement.setNull(14, jvm.java.sql.Types.TIMESTAMP)
                else:
                    statement.setString(14, timestamp)
            statement.addBatch()
            written += 1
        statement.executeBatch()
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        statement.close()
        connection.close()
    return written


def main() -> None:
    target = os.environ.get("GOLD_BROADCAST_ID", "")
    target_id = int(target) if target else None
    if target_id is not None and target_id < 1:
        raise SystemExit("GOLD_BROADCAST_ID must be a positive integer.")
    grace = int(os.environ["END_GRACE_MINUTES"])
    lookback = int(os.environ["REPROCESS_DAYS"])
    if grace < 0 or lookback < 1:
        raise SystemExit(
            "END_GRACE_MINUTES는 0 이상, REPROCESS_DAYS는 1 이상이어야 합니다."
        )
    if KNU_POSITIVE_THRESHOLD < 0 or KNU_NEGATIVE_THRESHOLD > 0:
        raise SystemExit("KNU 임계값은 positive >= 0, negative <= 0이어야 합니다.")
    spark = (
        SparkSession.builder.appName("Enshora Gold and KNU baseline")
        .config("spark.sql.session.timeZone", "Asia/Seoul")
        .getOrCreate()
    )
    try:
        ended = read_ended_broadcasts(spark, target_id).cache()
        broadcast_ids = ended.select("broadcast_id", "recent").collect()
        if not broadcast_ids:
            if target_id is not None:
                raise SystemExit(
                    f"No eligible studio session for broadcast {target_id}."
                )
            print("유예시간을 지난 미처리 범위의 종료 방송이 없습니다.")
            return
        keys = read_broadcast_keys(spark)
        orders = read_silver(spark, "orders")
        items = read_silver(spark, "order_items")
        trie, version = load_lexicon(spark)
        model_name = "knu_lexicon" if trie is not None else None
        full_rows = []
        no_sentiment_rows = []
        sales_only_rows = []
        all_sales = sales_metrics(
            orders, items, read_silver(spark, "payment_dates"), ended
        ).cache()
        for session in broadcast_ids:
            broadcast_id = session.broadcast_id
            broadcast_key = keys.get(broadcast_id)
            if not broadcast_key:
                continue
            chat = None
            if session.recent or target_id is not None:
                chat = chat_metrics(spark, broadcast_id, broadcast_key, trie)
            sales = (
                all_sales.where(col("broadcast_id") == broadcast_id)
                .drop("broadcast_id")
                .withColumn("broadcast_key", lit(broadcast_key))
            )
            if chat is None:
                sales_only_rows.extend(sales.collect())
                continue
            # 채팅이 수집되지 않은 날짜는 기존 채팅·감성 값을 유지한다.
            dates = chat.select("metric_date")
            sales_only_rows.extend(
                sales.join(dates, "metric_date", "left_anti").collect()
            )
            merged = merge_metrics(
                chat, sales.join(dates, "metric_date", "left_semi"), model_name, version
            )
            if trie is None:
                no_sentiment_rows.extend(merged.collect())
            else:
                full_rows.extend(merged.collect())
        if target_id is not None and not (
            full_rows or no_sentiment_rows or sales_only_rows
        ):
            raise SystemExit(f"No Gold rows produced for broadcast {target_id}.")
        if os.getenv("GOLD_PREVIEW") == "1":
            print(
                f"Gold 검증 완료: {len(full_rows) + len(no_sentiment_rows) + len(sales_only_rows)}행"
            )
            return
        run_at_utc = datetime.now(UTC).replace(tzinfo=None)
        written = 0
        written += jdbc_upsert(spark, full_rows, run_at_utc, "full")
        written += jdbc_upsert(spark, no_sentiment_rows, run_at_utc, "no_sentiment")
        written += jdbc_upsert(spark, sales_only_rows, run_at_utc, "sales_only")
        print(f"Gold·감성 결과 {written}건을 Admin DB에 upsert했습니다.")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
