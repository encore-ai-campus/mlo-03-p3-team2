from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from pydantic import HttpUrl

from admin.analytics.overview import apps, batch, fetch, outcome, samples, timestamp
from admin.config import Settings
from admin.security.schemas import PipelineStatus, Stage, StageKey, Status

INSTANCE = "192.168.0.164:9100"
TOPIC = "enshora.security.network.v1"
SENSOR_QUERY = f'up{{instance="{INSTANCE}",team="team02"}}'
KAFKA_QUERY = (
    "sum by (topic) (increase(kafka_topic_partition_current_offset"
    f'{{team="team02",topic="{TOPIC}"}}[10m]))'
)
YARN_STAGES: tuple[StageKey, ...] = ("bronze", "silver", "gold")


def yarn_stage(base: HttpUrl, key: StageKey, now: datetime) -> Stage:
    begin = int((now - timedelta(hours=24)).timestamp() * 1000)
    jobs = sorted(
        apps(
            base, applicationTags=f"enshora-security-{key}-v1", startedTimeBegin=begin
        ),
        key=lambda job: job["startedTime"],
        reverse=True,
    )
    step, _ = batch(key, jobs, now)
    last_at = step.last_at
    if jobs and last_at is None:
        job = jobs[0]
        last = job["startedTime"]
        if outcome(job) == "failed":
            last = job.get("finishedTime") or last
        last_at = timestamp(last)
    return Stage(key=key, status=step.status, last_at=last_at)


def sensor_status(up: float | None, increase: float | None) -> Status:
    if up == 0:
        return "failed"
    if up != 1 or increase is None:
        return "unavailable"
    return "ok" if increase > 0 else "warning"


def pipeline_status(settings: Settings, now: datetime) -> PipelineStatus:
    yarn = settings.admin_yarn_url
    prom = settings.admin_prometheus_url
    with ThreadPoolExecutor(max_workers=5) as pool:
        sensor = pool.submit(fetch, samples, prom, SENSOR_QUERY, "instance")
        kafka = pool.submit(fetch, samples, prom, KAFKA_QUERY, "topic")
        stages = {
            key: pool.submit(fetch, yarn_stage, yarn, key, now) for key in YARN_STAGES
        }

    up = (sensor.result() or {}).get(INSTANCE)
    increase = (kafka.result() or {}).get(TOPIC)
    kafka_status = "unavailable"
    if increase is not None:
        kafka_status = "ok" if increase > 0 else "warning"
    return PipelineStatus(
        stages=[
            Stage(
                key="sensor",
                status=sensor_status(up, increase),
                last_at=now if up is not None else None,
            ),
            Stage(
                key="kafka",
                status=kafka_status,
                last_at=now if increase is not None else None,
            ),
            *(result.result() or Stage(key=key) for key, result in stages.items()),
        ]
    )
