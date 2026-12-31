"""HDFS 경로 조회와 채팅 파티션 교체에 쓰는 공통 함수입니다."""

from __future__ import annotations

from py4j.java_gateway import JavaObject
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.types import StructType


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
