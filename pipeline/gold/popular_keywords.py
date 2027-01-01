"""최근 24시간 검색 횟수 상위 8개를 User DB에 반영합니다."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Sequence
from contextlib import closing
from datetime import UTC, datetime, timedelta

from py4j.java_gateway import JavaObject
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.functions import col, collate, count, lit
from pyspark.sql.functions import min as min_keyword

TOP_LIMIT = 8
logger = logging.getLogger(__name__)

UPSERT = """
    INSERT INTO popular_keywords (keyword, display_order, is_active)
    VALUES      (?, ?, TRUE)
    ON DUPLICATE KEY UPDATE
        display_order = VALUES(display_order)
      , is_active     = TRUE
"""


def ranked_keywords(events: DataFrame, cutoff: datetime) -> list[str]:
    start = cutoff - timedelta(hours=24)
    rows = (
        events.where(
            col("event_date").between(lit(start.date()), lit(cutoff.date()))
            & (col("received_at") >= lit(start))
            & (col("received_at") < lit(cutoff))
        )
        .groupBy("event_id")
        .agg(min_keyword("keyword").alias("keyword"))
        .groupBy(collate("keyword", "UNICODE_CI_AI").alias("keyword_key"))
        .agg(min_keyword("keyword").alias("keyword"), count("*").alias("search_count"))
        .orderBy(col("search_count").desc(), col("keyword"))
        .select("keyword")
        .limit(TOP_LIMIT)
        .collect()
    )
    return [row.keyword for row in rows]


def publish_ranking(
    spark: SparkSession,
    keywords: Sequence[str],
    jdbc_url: str,
    db_user: str,
    password_alias: str,
) -> None:
    context = spark.sparkContext
    jvm = context._jvm
    password = context._jsc.hadoopConfiguration().getPassword(password_alias)
    if password is None:
        raise RuntimeError(
            "Hadoop CredentialProvider에서 User DB 암호를 찾지 못했습니다."
        )
    properties = jvm.java.util.Properties()
    properties.setProperty("user", db_user)
    properties.setProperty("password", str(jvm.java.lang.String(password)))
    connection = jvm.org.mariadb.jdbc.Driver().connect(jdbc_url, properties)
    if connection is None:
        raise RuntimeError("User DB MariaDB JDBC URL을 확인해 주세요.")
    try:
        connection.setAutoCommit(False)
        update_ranking(connection, keywords)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def update_ranking(connection: JavaObject, keywords: Sequence[str]) -> None:
    if keywords:
        with closing(connection.prepareStatement(UPSERT)) as upsert:
            for rank, keyword in enumerate(keywords, start=1):
                upsert.setString(1, keyword)
                upsert.setInt(2, rank)
                upsert.addBatch()
            upsert.executeBatch()

    sql = "UPDATE popular_keywords SET is_active = FALSE WHERE is_active = TRUE"
    if keywords:
        placeholders = ", ".join("?" for _ in keywords)
        sql += f" AND keyword NOT IN ({placeholders})"
    with closing(connection.prepareStatement(sql)) as deactivate:
        for index, keyword in enumerate(keywords, start=1):
            deactivate.setString(index, keyword)
        deactivate.executeUpdate()

    # Spark와 MariaDB의 문자열 동등성 차이로 순위가 누락되면 직전 순위를 보존합니다.
    with (
        closing(connection.createStatement()) as verify,
        closing(
            verify.executeQuery("SELECT COUNT(*) FROM popular_keywords WHERE is_active")
        ) as result,
    ):
        result.next()
        if result.getInt(1) != len(keywords):
            raise RuntimeError(
                "인기 검색어를 DB에 서로 다른 순위로 저장하지 못했습니다."
            )


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--search-root", required=True)
    parser.add_argument("--jdbc-url", required=True)
    parser.add_argument("--db-user", required=True)
    parser.add_argument("--password-alias", required=True)
    parser.add_argument("--cutoff-epoch", type=int, required=True)
    args = parser.parse_args()

    if args.cutoff_epoch <= 0 or args.cutoff_epoch % (30 * 60):
        parser.error("--cutoff-epoch는 30분 경계의 Unix 시각이어야 합니다.")
    cutoff = datetime.fromtimestamp(args.cutoff_epoch, UTC)
    spark = (
        SparkSession.builder.appName("Enshora Gold popular keywords")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    try:
        # 스트리밍 sink의 메타데이터까지 읽어 공개가 끝난 Parquet만 집계합니다.
        events = spark.read.parquet(args.search_root)
        keywords = ranked_keywords(events, cutoff)
        publish_ranking(
            spark, keywords, args.jdbc_url, args.db_user, args.password_alias
        )
        logger.info(
            "인기 검색어 %d개 반영 (%s 기준)", len(keywords), cutoff.isoformat()
        )
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
