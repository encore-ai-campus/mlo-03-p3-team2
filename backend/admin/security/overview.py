from concurrent.futures import ThreadPoolExecutor
from math import isfinite

from pydantic import HttpUrl

from admin.analytics.overview import fetch, prometheus
from admin.config import Settings
from admin.security.schemas import PipelineStatus, Stage, StageKey, Status

FLUENT_BIT_QUERY = 'up{job="team02",component="ids-fluent-bit"}'
SNORT_QUERY = (
    "sum(increase(fluentbit_input_records_total"
    '{job="team02",component="ids-fluent-bit",name="snort_conn"}[10m]))'
)
KAFKA_QUERY = (
    "sum(increase(kafka_topic_partition_current_offset"
    '{team="team02",topic="enshora.security.network.v1"}[10m]))'
)
SPARK_GOLD_QUERY = (
    'min(enshora_spark_app_last_age_seconds{app_name="Enshora Security Gold"})'
)
UNKNOWN_DETAIL = "상태를 조회할 수 없음"


def metric(base: HttpUrl, query: str) -> float | None:
    rows = prometheus(base, query)
    if not rows:
        return None
    value = float(rows[0]["value"][1])
    return value if isfinite(value) else None


def count_stage(key: StageKey, label: str, value: float | None, unit: str) -> Stage:
    status: Status = "unknown"
    detail = UNKNOWN_DETAIL
    if value is not None:
        status = "healthy" if value > 0 else "degraded"
        count = f"{int(value)}건" if value > 0 else "없음"
        detail = f"최근 10분 {unit} {count}"
    return Stage(key=key, label=label, status=status, detail=detail)


def pipeline_status(settings: Settings) -> PipelineStatus:
    with ThreadPoolExecutor(max_workers=4) as pool:
        requests = [
            pool.submit(fetch, metric, settings.admin_prometheus_url, query)
            for query in (FLUENT_BIT_QUERY, SNORT_QUERY, KAFKA_QUERY, SPARK_GOLD_QUERY)
        ]
        up, snort, kafka, age = (request.result() for request in requests)

    fluent_status, fluent_detail = {
        1: ("healthy", "응답 정상"),
        0: ("degraded", "응답 없음"),
    }.get(up, ("unknown", UNKNOWN_DETAIL))

    gold_status: Status = "unknown"
    gold_detail = UNKNOWN_DETAIL
    if age is not None:
        gold_status = "healthy" if age <= 3600 else "degraded"
        elapsed = f"{int(age // 3600)}시간" if age >= 3600 else f"{int(age // 60)}분"
        gold_detail = f"{elapsed} 전 실행"

    stages = [
        count_stage(
            "snort", "haproxy-01 Snort 3", snort if up == 1 else None, "연결 기록"
        ),
        Stage(
            key="fluent_bit",
            label="Fluent Bit",
            status=fluent_status,
            detail=fluent_detail,
        ),
        count_stage("kafka", "Kafka", kafka, "메시지"),
        Stage(
            key="spark_gold", label="Spark Gold", status=gold_status, detail=gold_detail
        ),
    ]
    statuses = {stage.status for stage in stages}
    overall = next(
        status for status in ("degraded", "unknown", "healthy") if status in statuses
    )
    return PipelineStatus(overall=overall, stages=stages)
