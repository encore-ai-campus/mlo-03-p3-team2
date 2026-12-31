"""종료된 방송의 Gold 집계와 감성분석 결과를 Admin DB에 적재합니다."""

from __future__ import annotations

import hashlib
import logging
import os
import re
from collections import Counter, defaultdict
from contextlib import closing
from datetime import UTC, date, datetime
from itertools import islice
from uuid import uuid4

from kc_electra import LABELS, MODEL_NAME, MODEL_REVISION, InferenceTimeout, KcElectra
from knu_lexicon import LexiconTrie
from py4j.java_gateway import JavaObject
from pyspark.sql import Column, DataFrame, Row, SparkSession, Window
from pyspark.sql.functions import (
    coalesce,
    col,
    count_distinct,
    expr,
    floor,
    lit,
    regexp_replace,
    row_number,
    timestamp_micros,
    timestamp_millis,
    timestamp_seconds,
    to_date,
    trim,
    try_to_timestamp,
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
    TimestampNTZType,
    TimestampType,
)

logger = logging.getLogger(__name__)

CHAT_ROOT = os.getenv("HDFS_CHAT_BRONZE_ROOT", "/bronze/enshora/chat")
SILVER_ROOT = os.getenv("HDFS_SILVER_ROOT", "/silver/enshora")
CHAT_GOLD_ROOT = os.getenv("HDFS_CHAT_GOLD_ROOT", "/gold/enshora/chat-daily")
ANALYTICS_GOLD_ROOT = os.getenv(
    "HDFS_ANALYTICS_GOLD_ROOT",
    "/test/enshora-gold-preview/gold/analytics-daily"
    if os.getenv("GOLD_PREVIEW") == "1"
    else "/gold/enshora/analytics-daily",
)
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

SALES_COLUMNS = (
    "sold_quantity",
    "sales_amount",
    "gross_sales_amount",
    "paid_order_count",
    "refund_amount",
    "refunded_order_count",
    "cancelled_order_count",
)
ACTIVITY_COLUMNS = ("watch_count", "product_view_count")
NULL_PRESERVED_COLUMNS = ("like_count", *ACTIVITY_COLUMNS)
SENTIMENT_COUNT_COLUMNS = (
    "positive_count",
    "neutral_count",
    "negative_count",
    "analyzed_chat_count",
)
CHAT_COUNT_COLUMNS = ("chat_count", "total_chat_count", *SENTIMENT_COUNT_COLUMNS)
CHAT_SENTIMENT_COLUMNS = (*SENTIMENT_COUNT_COLUMNS, "model_name", "model_version")
GOLD_SCHEMA = StructType(
    [
        StructField("metric_date", DateType(), False),
        StructField("broadcast_key", StringType(), False),
        *(
            StructField(name, LongType())
            for name in (*SALES_COLUMNS, *NULL_PRESERVED_COLUMNS, *CHAT_COUNT_COLUMNS)
        ),
        StructField("model_name", StringType()),
        StructField("model_version", StringType()),
        StructField("load_mode", StringType(), False),
        StructField("gold_updated_at", TimestampNTZType(), False),
    ]
)
LOAD_MODES = ("full", "no_sentiment", "sales_only", "watch_only")
RUN_ID_PATTERN = re.compile(r"\d{8}T\d{12}Z-[0-9a-f]{32}")
COMMITTED_MARKER = "_DB_COMMITTED"


def upsert_sql(*updated: str) -> str:
    columns = ("metric_date", "broadcast_key", *updated)
    updates = ",\n     ".join(
        f"{name} = COALESCE(VALUES({name}), {name})"
        if name in NULL_PRESERVED_COLUMNS
        else f"{name} = VALUES({name})"
        for name in updated
    )
    return f"""
INSERT INTO admin_analytics_results ({", ".join(columns)})
VALUES ({", ".join("?" for _ in columns)})
ON DUPLICATE KEY UPDATE
       {updates}
"""


UPSERT_SQL = upsert_sql(
    *SALES_COLUMNS,
    *NULL_PRESERVED_COLUMNS,
    "chat_count",
    "gold_updated_at",
    "positive_count",
    "neutral_count",
    "negative_count",
    "analyzed_chat_count",
    "total_chat_count",
    "model_name",
    "model_version",
    "model_run_at",
)
UPSERT_NO_SENTIMENT_SQL = upsert_sql(
    *SALES_COLUMNS,
    *NULL_PRESERVED_COLUMNS,
    "chat_count",
    "gold_updated_at",
    "total_chat_count",
)
UPSERT_SALES_ONLY_SQL = upsert_sql(
    *SALES_COLUMNS, *NULL_PRESERVED_COLUMNS, "gold_updated_at"
)
UPSERT_WATCH_ONLY_SQL = upsert_sql(*ACTIVITY_COLUMNS, "gold_updated_at")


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


def model_counts(eligible: DataFrame, classifier: KcElectra) -> DataFrame:
    messages = (
        eligible.where("is_analysis_eligible")
        .select(
            "message_id",
            "metric_date",
            trim(regexp_replace("body_clean", r"\[전화번호\]", " ")).alias("body"),
        )
        .where(col("body") != "")
    )
    counts: dict[date, Counter[str]] = defaultdict(Counter)
    rows = messages.toLocalIterator(prefetchPartitions=False)
    while batch := list(islice(rows, classifier.batch_size)):
        labels = classifier.classify([(row.message_id, row.body) for row in batch])
        for row, label in zip(batch, labels, strict=True):
            counts[row.metric_date][label] += 1
    return eligible.sparkSession.createDataFrame(
        [
            (day, *(labels[label] for label in LABELS), sum(labels.values()))
            for day, labels in counts.items()
        ],
        "metric_date date, positive_count long, neutral_count long, "
        "negative_count long, analyzed_chat_count long",
    )


def chat_metrics(
    silver: DataFrame,
    broadcast_key: str,
    trie: LexiconTrie | None,
    model_version: str | None,
    classifier: KcElectra | None = None,
) -> DataFrame:
    eligible = silver.where("is_aggregation_eligible OR is_deleted").where(
        col("metric_date").isNotNull()
    )
    chat_count = spark_sum(when(col("is_aggregation_eligible"), 1).otherwise(0)).alias(
        "chat_count"
    )
    if classifier is not None:
        grouped = (
            eligible.groupBy("metric_date")
            .agg(chat_count)
            .join(model_counts(eligible, classifier), "metric_date", "left")
            .fillna(0, subset=list(SENTIMENT_COUNT_COLUMNS))
        )
        model_name = MODEL_NAME
    elif trie is not None:
        model_name = "knu_lexicon"
        lexicon = silver.sparkSession.sparkContext.broadcast(trie)

        @udf(returnType=SENTIMENT_SCHEMA)
        def analyze(body: str | None) -> tuple[int, int, str | None]:
            return lexicon.value.score(
                body, KNU_POSITIVE_THRESHOLD, KNU_NEGATIVE_THRESHOLD
            )

        eligible = eligible.withColumn(
            "sentiment",
            analyze(
                when(
                    col("is_analysis_eligible"),
                    regexp_replace(col("body_clean"), r"\[전화번호\]", " "),
                )
            ),
        )
        grouped = eligible.groupBy("metric_date").agg(
            chat_count,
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
    else:
        model_name = None
        grouped = eligible.groupBy("metric_date").agg(chat_count)
        for name in SENTIMENT_COUNT_COLUMNS:
            grouped = grouped.withColumn(name, lit(None).cast("long"))
    return (
        grouped.withColumn("broadcast_key", lit(broadcast_key))
        .withColumn("total_chat_count", col("chat_count"))
        .withColumn("model_name", lit(model_name).cast("string"))
        .withColumn("model_version", lit(model_version).cast("string"))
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


def chat_partition_backup(target: JavaObject) -> JavaObject:
    return target.getParent().suffix(f"/._{target.getName()}.previous")


def replace_chat_partition(
    filesystem: JavaObject, staged: JavaObject, target: JavaObject
) -> None:
    """완성된 파티션만 공개하고 이전 실행이 남긴 백업을 복구합니다."""
    parent = target.getParent()
    hidden_backup = chat_partition_backup(target)
    if filesystem.exists(hidden_backup):
        if filesystem.exists(target):
            filesystem.delete(hidden_backup, True)
        elif not filesystem.rename(hidden_backup, target):
            raise RuntimeError(f"채팅 파티션 복구 실패: {target}")
    filesystem.mkdirs(parent)
    if filesystem.exists(target) and not filesystem.rename(target, hidden_backup):
        raise RuntimeError(f"기존 채팅 파티션 이동 실패: {target}")
    try:
        if not filesystem.rename(staged, target):
            raise RuntimeError(f"채팅 파티션 공개 실패: {target}")
    except Exception:
        if filesystem.exists(hidden_backup) and not filesystem.exists(target):
            filesystem.rename(hidden_backup, target)
        raise
    if filesystem.exists(hidden_backup):
        filesystem.delete(hidden_backup, True)


def preserve_chat_sentiment(
    spark: SparkSession, filesystem: JavaObject, target: JavaObject, staged: JavaObject
) -> JavaObject:
    previous = target if filesystem.exists(target) else chat_partition_backup(target)
    if not filesystem.exists(previous):
        return staged
    values = spark.read.parquet(str(previous)).select(*CHAT_SENTIMENT_COLUMNS).first()
    if values is None:
        return staged
    updated = spark.read.parquet(str(staged))
    replacement = staged.suffix(".preserved")
    updated.withColumns(
        {
            name: lit(values[name]).cast(updated.schema[name].dataType)
            for name in CHAT_SENTIMENT_COLUMNS
        }
    ).write.parquet(str(replacement))
    return replacement


def materialize_chat(
    spark: SparkSession,
    broadcast_id: int,
    broadcast_key: str,
    trie: LexiconTrie | None,
    model_version: str | None,
    classifier: KcElectra | None = None,
) -> tuple[DataFrame | None, bool]:
    partition = f"broadcast_id={broadcast_id}"
    bronze = read_parquet_or_empty(
        spark, f"{CHAT_ROOT}/{partition}", CHAT_SCHEMA, base_path=CHAT_ROOT
    )
    if bronze.isEmpty():
        return None, False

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
    timed_out = False
    try:
        metrics = chat_metrics(silver, broadcast_key, trie, model_version, classifier)
    except InferenceTimeout as exc:
        logger.warning("방송 %s 감성 미실행 처리: %s", broadcast_id, exc)
        timed_out = True
        metrics = chat_metrics(silver, broadcast_key, None, None)

    gold_root = path(CHAT_GOLD_ROOT)
    gold_fs = gold_root.getFileSystem(conf)
    gold_stage = path(gold_root, f"._{partition}-{uuid4().hex}")
    published = []
    try:
        metrics.coalesce(1).write.partitionBy("metric_date").parquet(str(gold_stage))
        for status in gold_fs.listStatus(gold_stage):
            staged = status.getPath()
            if status.isDirectory() and staged.getName().startswith("metric_date="):
                target = path(path(gold_root, staged.getName()), partition)
                if timed_out:
                    staged = preserve_chat_sentiment(spark, gold_fs, target, staged)
                replace_chat_partition(gold_fs, staged, target)
                published.append(str(target))
    finally:
        gold_fs.delete(gold_stage, True)
    if not published:
        return None, timed_out
    result = (
        spark.read.option("basePath", str(gold_root))
        .parquet(*published)
        .withColumn("metric_date", to_date("metric_date"))
        .drop("broadcast_id", "model_name", "model_version")
    )
    if timed_out:
        result = result.withColumns(
            {name: lit(None).cast("long") for name in SENTIMENT_COUNT_COLUMNS}
        )
    return result, timed_out


def sales_metrics(
    orders: DataFrame, items: DataFrame, payment_dates: DataFrame, ended: DataFrame
) -> DataFrame:
    linked = items.withColumnRenamed("source_broadcast_id", "broadcast_id").join(
        ended.select("broadcast_id"), "broadcast_id"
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
    # 주문 하나를 결제·환불·취소 날짜별 행으로 나눠 각 날짜에 집계한다.
    events = (
        linked.join(orders, "order_id")
        .select(
            "broadcast_id",
            "order_id",
            "status",
            "quantity",
            (unit_price * col("quantity")).alias("line_amount"),
            when(col("status").isin("paid", "refunded"), to_date("paid_at")).alias(
                "payment"
            ),
            when(col("status") == "refunded", to_date("refunded_at")).alias("refund"),
            when(
                (col("status") == "cancelled") & col("paid_at").isNull(),
                to_date("cancelled_at"),
            ).alias("cancellation"),
        )
        .unpivot(
            ["broadcast_id", "order_id", "status", "quantity", "line_amount"],
            ["payment", "refund", "cancellation"],
            "event_type",
            "metric_date",
        )
        .where(col("metric_date").isNotNull())
    )
    payment = col("event_type") == "payment"
    refund = col("event_type") == "refund"
    cancellation = col("event_type") == "cancellation"
    paid = payment & (col("status") == "paid")
    totals = events.groupBy(*keys).agg(
        spark_sum(when(paid, col("quantity"))).cast("long").alias("sold_quantity"),
        spark_sum(when(paid, col("line_amount"))).cast("long").alias("sales_amount"),
        spark_sum(when(payment, col("line_amount")))
        .cast("long")
        .alias("gross_sales_amount"),
        count_distinct(when(payment, col("order_id"))).alias("paid_order_count"),
        spark_sum(when(refund, col("line_amount"))).cast("long").alias("refund_amount"),
        count_distinct(when(refund, col("order_id"))).alias("refunded_order_count"),
        count_distinct(when(cancellation, col("order_id"))).alias(
            "cancelled_order_count"
        ),
    )
    return dates.join(totals, keys, "full").fillna(0, subset=list(SALES_COLUMNS))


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
        combined.fillna(0, subset=list(SALES_COLUMNS))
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
        "watch_only": UPSERT_WATCH_ONLY_SQL,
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
    columns = (
        ACTIVITY_COLUMNS
        if mode == "watch_only"
        else (*SALES_COLUMNS, *NULL_PRESERVED_COLUMNS)
    )
    if mode in ("full", "no_sentiment"):
        columns = (*columns, "chat_count")
    written = 0
    try:
        for row in rows:
            statement.setDate(1, jvm.java.sql.Date.valueOf(str(row.metric_date)))
            statement.setString(2, row.broadcast_key)
            values = [getattr(row, name) for name in columns]
            for index, value in enumerate(values, start=3):
                if value is None:
                    statement.setNull(index, jvm.java.sql.Types.BIGINT)
                else:
                    statement.setLong(index, int(value))
            timestamp = run_at_utc.strftime("%Y-%m-%d %H:%M:%S.%f")
            timestamp_index = 3 + len(values)
            statement.setString(timestamp_index, timestamp)
            if mode == "no_sentiment":
                statement.setLong(timestamp_index + 1, int(row.total_chat_count or 0))
            elif mode == "full":
                for index, name in enumerate(
                    (
                        "positive_count",
                        "neutral_count",
                        "negative_count",
                        "analyzed_chat_count",
                        "total_chat_count",
                    ),
                    start=timestamp_index + 1,
                ):
                    value = getattr(row, name)
                    if value is None:
                        statement.setNull(index, jvm.java.sql.Types.BIGINT)
                    else:
                        statement.setLong(index, int(value))
                for index, value in enumerate(
                    (row.model_name, row.model_version), start=timestamp_index + 6
                ):
                    if value is None:
                        statement.setNull(index, jvm.java.sql.Types.VARCHAR)
                    else:
                        statement.setString(index, value)
                if row.model_name is None:
                    statement.setNull(timestamp_index + 8, jvm.java.sql.Types.TIMESTAMP)
                else:
                    statement.setString(timestamp_index + 8, timestamp)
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


def publish_gold(
    spark: SparkSession, rows_by_mode: dict[str, list[Row]], preview: bool
) -> JavaObject:
    run_at = datetime.now(UTC)
    run_id = f"{run_at:%Y%m%dT%H%M%S%fZ}-{uuid4().hex}"
    if preview:
        run_id = f"preview-{run_id}"
    rows = []
    for mode, metrics in rows_by_mode.items():
        for row in metrics:
            values = row.asDict()
            values["load_mode"] = mode
            values["gold_updated_at"] = run_at.replace(tzinfo=None)
            rows.append(tuple(values.get(name) for name in GOLD_SCHEMA.fieldNames()))
    keys = {(row[0], row[1]) for row in rows}
    if len(keys) != len(rows) or any(not date or not key for date, key in keys):
        raise ValueError("통합 Gold의 날짜·방송 키가 누락되었거나 중복되었습니다.")

    path = spark.sparkContext._jvm.org.apache.hadoop.fs.Path
    root = path(ANALYTICS_GOLD_ROOT)
    fs = root.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())
    staging = path(root, f"._{run_id}")
    published = path(root, run_id)
    try:
        (
            spark.createDataFrame(rows, GOLD_SCHEMA)
            .write.partitionBy("metric_date")
            .parquet(str(staging))
        )
        staged = read_gold(spark, staging)
        if staged.count() != len(rows):
            raise RuntimeError(f"통합 Gold 저장 건수가 일치하지 않습니다: {staging}")
        if fs.exists(published) or not fs.rename(staging, published):
            raise RuntimeError(f"통합 Gold 공개 실패: {published}")
    finally:
        fs.delete(staging, True)
    print(f"통합 Gold 공개 완료: {published}", flush=True)
    return published


def read_gold(spark: SparkSession, published: JavaObject) -> DataFrame:
    frame = spark.read.parquet(str(published)).withColumn(
        "metric_date", to_date("metric_date")
    )
    # 이전 배치에서 공개했으나 아직 DB 적재를 마치지 않은 실행도 읽습니다.
    for name in ACTIVITY_COLUMNS:
        if name not in frame.columns:
            frame = frame.withColumn(name, lit(None).cast("long"))
    if dict(frame.dtypes) != {
        field.name: field.dataType.simpleString() for field in GOLD_SCHEMA
    }:
        raise ValueError(f"통합 Gold 스키마가 일치하지 않습니다: {published}")
    return frame


def pending_gold(spark: SparkSession, requested_id: str) -> JavaObject | None:
    path = spark.sparkContext._jvm.org.apache.hadoop.fs.Path
    root = path(ANALYTICS_GOLD_ROOT)
    fs = root.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())
    pending = []
    if fs.exists(root):
        for status in fs.listStatus(root):
            run = status.getPath()
            if (
                status.isDirectory()
                and RUN_ID_PATTERN.fullmatch(run.getName())
                and not fs.exists(path(run, COMMITTED_MARKER))
            ):
                pending.append(run)
    if len(pending) > 1:
        raise RuntimeError(
            "미적재 Gold 실행이 여러 개입니다. 공개 및 적재 순서를 확인하세요."
        )
    run = next(iter(pending), None)
    if requested_id and (run is None or requested_id != run.getName()):
        raise ValueError("GOLD_REPLAY_RUN_ID는 미적재 운영 실행 ID여야 합니다.")
    return run


def load_gold(spark: SparkSession, published: JavaObject, preview: bool) -> None:
    rows = read_gold(spark, published).orderBy("metric_date", "broadcast_key").collect()
    timestamps = {row.gold_updated_at for row in rows}
    if len(timestamps) != 1 or None in timestamps:
        raise ValueError(f"통합 Gold 집계 시각이 유효하지 않습니다: {published}")
    if any(row.load_mode not in LOAD_MODES for row in rows):
        raise ValueError(f"통합 Gold 적재 모드가 유효하지 않습니다: {published}")
    if preview:
        print(f"Gold 검증 완료: {len(rows)}행")
        return
    run_at = timestamps.pop()
    written = 0
    for mode in LOAD_MODES:
        written += jdbc_upsert(
            spark, [row for row in rows if row.load_mode == mode], run_at, mode
        )
    path = spark.sparkContext._jvm.org.apache.hadoop.fs.Path
    fs = published.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())
    if not fs.createNewFile(path(published, COMMITTED_MARKER)):
        raise RuntimeError(f"통합 Gold 적재 완료 기록 실패: {published}")
    print(f"통합 Gold {written}건을 Admin DB에 upsert했습니다: {published}")


def main() -> None:
    preview = os.getenv("GOLD_PREVIEW") == "1"
    replay_id = os.getenv("GOLD_REPLAY_RUN_ID", "")
    if replay_id and (preview or os.getenv("GOLD_BROADCAST_ID")):
        raise SystemExit(
            "GOLD_REPLAY_RUN_ID는 미리보기·방송 지정과 함께 사용할 수 없습니다."
        )
    spark = (
        SparkSession.builder.appName("Enshora Gold broadcast batch")
        .config("spark.sql.session.timeZone", "Asia/Seoul")
        .getOrCreate()
    )
    try:
        pending = None if preview else pending_gold(spark, replay_id)
        if pending is not None:
            load_gold(spark, pending, preview=False)
            if replay_id or not os.getenv("GOLD_BROADCAST_ID"):
                return
        run_batch(spark, preview)
    finally:
        spark.stop()


def daily_watches(watches: DataFrame, ended: DataFrame) -> DataFrame:
    return (
        watches.join(ended.select("broadcast_id", "ended_at"), "broadcast_id")
        .where(col("watched_at") <= col("ended_at"))
        .withColumn("metric_date", to_date("watched_at"))
        .groupBy("broadcast_id", "metric_date")
        .count()
        .withColumnRenamed("count", "watch_count")
    )


def daily_product_views(views: DataFrame, ended: DataFrame) -> DataFrame:
    # 방송 종료 이후 다시보기에서 발생한 상품 조회도 집계한다.
    return (
        views.join(ended.select("broadcast_id"), "broadcast_id")
        .withColumn("metric_date", to_date("viewed_at"))
        .groupBy("broadcast_id", "metric_date")
        .count()
        .withColumnRenamed("count", "product_view_count")
    )


def run_batch(spark: SparkSession, preview: bool) -> None:
    mode = os.getenv("GOLD_SENTIMENT_MODE", "legacy")
    if mode == "legacy":
        build_gold(spark, preview, None)
    elif mode == "kcelectra":
        batch_size = int(os.getenv("KCELECTRA_BATCH_SIZE", "16"))
        if batch_size < 1:
            raise ValueError("KCELECTRA_BATCH_SIZE는 양수여야 합니다.")
        with closing(KcElectra(batch_size)) as classifier:
            build_gold(spark, preview, classifier)
    else:
        raise ValueError("GOLD_SENTIMENT_MODE는 legacy 또는 kcelectra여야 합니다.")


def build_gold(
    spark: SparkSession, preview: bool, classifier: KcElectra | None
) -> None:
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
    if classifier is None and (
        KNU_POSITIVE_THRESHOLD < 0 or KNU_NEGATIVE_THRESHOLD > 0
    ):
        raise SystemExit("KNU 임계값은 positive >= 0, negative <= 0이어야 합니다.")
    ended = read_ended_broadcasts(spark, target_id).cache()
    broadcast_ids = ended.select("broadcast_id", "recent", "metric_date").collect()
    if not broadcast_ids:
        if target_id is not None:
            raise SystemExit(f"No eligible studio session for broadcast {target_id}.")
        print("유예시간을 지난 미처리 범위의 종료 방송이 없습니다.")
        return
    keys = read_broadcast_keys(spark)
    orders = read_silver(spark, "orders")
    items = read_silver(spark, "order_items")
    if classifier is None:
        trie, version = load_lexicon(spark)
        model_name = "knu_lexicon" if trie is not None else None
    else:
        trie, model_name, version = None, MODEL_NAME, MODEL_REVISION
    full_rows = []
    no_sentiment_rows = []
    sales_only_rows = []
    all_sales = sales_metrics(
        orders, items, read_silver(spark, "payment_dates"), ended
    ).cache()
    likes = {
        row.broadcast_id: row.like_count
        for row in read_silver(spark, "broadcast_likes").collect()
    }
    activity = (
        daily_watches(read_silver(spark, "broadcast_watches"), ended)
        .join(
            daily_product_views(read_silver(spark, "product_views"), ended),
            ["broadcast_id", "metric_date"],
            "full_outer",
        )
        .cache()
    )
    watch_only_rows = []
    for session in broadcast_ids:
        broadcast_id = session.broadcast_id
        broadcast_key = keys.get(broadcast_id)
        if not broadcast_key:
            continue
        chat = None
        timed_out = False
        if session.recent or target_id is not None:
            chat, timed_out = materialize_chat(
                spark, broadcast_id, broadcast_key, trie, version, classifier
            )
        sales = (
            all_sales.where(col("broadcast_id") == broadcast_id)
            .drop("broadcast_id")
            .withColumn("broadcast_key", lit(broadcast_key))
        )
        daily_activity = activity.where(col("broadcast_id") == broadcast_id).drop(
            "broadcast_id"
        )
        known_dates = sales.select("metric_date")
        if chat is not None:
            known_dates = known_dates.union(chat.select("metric_date"))
        watch_only_rows.extend(
            daily_activity.join(known_dates, "metric_date", "left_anti")
            .withColumn("broadcast_key", lit(broadcast_key))
            .collect()
        )
        sales = sales.join(daily_activity, "metric_date", "left")
        count_on_end_date = when(
            col("metric_date") == lit(session.metric_date),
            lit(likes.get(broadcast_id)),
        ).cast("long")
        if chat is None:
            sales_only_rows.extend(
                sales.withColumn("like_count", count_on_end_date).collect()
            )
            continue
        # 채팅이 수집되지 않은 날짜는 기존 채팅·감성 값을 유지한다.
        dates = chat.select("metric_date")
        sales_only_rows.extend(
            sales.join(dates, "metric_date", "left_anti")
            .withColumn("like_count", count_on_end_date)
            .collect()
        )
        broadcast_model = None if timed_out else model_name
        broadcast_version = None if timed_out else version
        merged = (
            merge_metrics(
                chat,
                sales.join(dates, "metric_date", "left_semi"),
                broadcast_model,
                broadcast_version,
            )
            .drop(*ACTIVITY_COLUMNS)
            .join(daily_activity, "metric_date", "left")
            .withColumn("like_count", count_on_end_date)
        )
        if broadcast_model is None:
            no_sentiment_rows.extend(merged.collect())
        else:
            full_rows.extend(merged.collect())
    rows_by_mode = {
        "full": full_rows,
        "no_sentiment": no_sentiment_rows,
        "sales_only": sales_only_rows,
        "watch_only": watch_only_rows,
    }
    if not any(rows_by_mode.values()):
        if target_id is not None:
            raise SystemExit(f"No Gold rows produced for broadcast {target_id}.")
        print("저장할 통합 Gold 집계가 없습니다.")
        return
    published = publish_gold(spark, rows_by_mode, preview)
    load_gold(spark, published, preview)


if __name__ == "__main__":
    main()
