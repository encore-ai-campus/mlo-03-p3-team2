import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from http.client import HTTPException
from math import isfinite
from typing import Any, Literal
from urllib.parse import urlencode

from pydantic import BaseModel, HttpUrl, SecretStr
from sqlalchemy import Connection
from sqlalchemy.exc import SQLAlchemyError

from admin.analytics import pipeline, repository
from admin.config import Settings

TAGS = ("enshora-bronze-raw-v1", "enshora-bronze-chat-v1")
SILVER = "Enshora Silver compaction"
GOLD = "Enshora Gold broadcast batch"
RunStatus = Literal["succeeded", "failed", "running", "not_run"]
LAG_GROUPS = (
    ("admin-metrics", "관리자 실시간 통계", "enshora-admin-realtime-v1-metrics-v2"),
    ("admin-lists", "관리자 목록", "enshora-admin-realtime-v1-lists-v2"),
    ("search", "상품 검색", "connect-enshora-user-products-es-sink-v2"),
    ("product-detail", "상품 상세", "connect-enshora-user-products-mongodb-sink-v2"),
    ("live-products", "라이브 상품 목록", "enshora-live-product-catalog-v2"),
    ("video-broadcasts", "영상 방송 목록", "enshora-video-broadcast-catalog-v1"),
)
LAG_QUERY = (
    'sum by (consumergroup) (clamp_min(kafka_consumergroup_lag{team="team02"}, 0))'
)
HDFS_METRICS = {
    "missing_blocks": "enshora_hdfs_missing_blocks",
    "corrupt_blocks": "enshora_hdfs_corrupt_blocks",
    "under_replicated_blocks": "enshora_hdfs_under_replicated_blocks",
    "dead_nodes": "enshora_hdfs_dead_datanodes",
}


class Step(BaseModel):
    key: Literal["collect", "bronze", "silver", "gold", "publish"]
    status: Literal[
        "ok", "running", "failed", "delayed", "warning", "unknown", "unavailable"
    ] = "unavailable"
    last_at: datetime | None = None
    row_count: int | None = None


class Run(BaseModel):
    started_at: datetime
    silver: RunStatus
    gold: RunStatus


class Storage(BaseModel):
    key: str
    label: str
    status: Literal["ok", "warning", "danger", "unavailable"] = "unavailable"
    used_bytes: int | None = None
    total_bytes: int | None = None
    used_percent: float | None = None


class Lag(BaseModel):
    key: str
    label: str
    status: Literal["ok", "delayed", "unavailable"] = "unavailable"
    messages: int | None = None


class Hdfs(BaseModel):
    status: Literal["ok", "warning", "danger", "unavailable"] = "unavailable"
    missing_blocks: int | None = None
    corrupt_blocks: int | None = None
    under_replicated_blocks: int | None = None
    dead_nodes: int | None = None


class Overview(BaseModel):
    checked_at: datetime
    steps: list[Step]
    runs: list[Run]
    runs_status: Literal["ok", "unavailable"]
    storages: list[Storage]
    lags: list[Lag]
    hdfs: Hdfs


def fetch(read: Callable, base: HttpUrl | None, *args: Any) -> Any:
    if base is None:
        return None
    try:
        return read(base, *args)
    except (
        OSError,
        HTTPException,
        LookupError,
        TypeError,
        ValueError,
        AttributeError,
        OverflowError,
    ):
        # 외부 응답 오류는 해당 조회에만 반영하고 요청 정보는 노출하지 않는다.
        return None


def connector(base: HttpUrl, service: str) -> bool:
    data = pipeline.read_json(
        base, f"/connectors/enshora-{service}-mariadb-source/status"
    )
    tasks = data["tasks"]
    return (
        data["connector"]["state"] == "RUNNING"
        and bool(tasks)
        and all(task["state"] == "RUNNING" for task in tasks)
    )


def apps(base: HttpUrl, **params: str | int) -> list[dict]:
    data = pipeline.read_json(base, "/ws/v1/cluster/apps?" + urlencode(params))["apps"]
    return [] if data in (None, {}) else data["app"]


def timestamp(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, UTC)


def bronze(base: HttpUrl) -> Step:
    running = {}
    for app in apps(base, states="RUNNING", applicationTags=",".join(TAGS)):
        if app["state"] == "RUNNING":
            for tag in app["applicationTags"].split(","):
                if tag.strip() in TAGS:
                    running[tag.strip()] = max(
                        running.get(tag.strip(), 0), app["startedTime"]
                    )
    return Step(
        key="bronze",
        status="running" if len(running) == 2 else "failed",
        last_at=timestamp(max(running.values())) if running else None,
    )


def outcome(app: dict) -> RunStatus:
    if app["state"] in ("FAILED", "KILLED") or app["finalStatus"] in (
        "FAILED",
        "KILLED",
    ):
        return "failed"
    if app["finalStatus"] == "SUCCEEDED":
        return "succeeded"
    return "running"


def batch(key: str, jobs: list[dict], now: datetime) -> tuple[Step, dict | None]:
    success = max(
        (j for j in jobs if outcome(j) == "succeeded"),
        key=lambda j: j["finishedTime"],
        default=None,
    )
    last = timestamp(success["finishedTime"]) if success else None
    status = outcome(jobs[0]) if jobs else "unknown"
    if status == "succeeded":
        status = "delayed" if now - last > timedelta(hours=1) else "ok"
    return Step(key=key, status=status, last_at=last), success


def history(base: HttpUrl, now: datetime) -> tuple[Step, Step, list[Run], dict | None]:
    begin = int((now - timedelta(days=1)).timestamp() * 1000)
    jobs = sorted(
        apps(base, limit=1000, startedTimeBegin=begin),
        key=lambda j: j["startedTime"],
        reverse=True,
    )
    silver = [j for j in jobs if j["name"] == SILVER]
    gold = [j for j in jobs if j["name"] == GOLD]
    runs = []
    for i, job in enumerate(silver[:12]):
        start = job["startedTime"]
        match = next(
            (
                g
                for g in gold
                if start <= g["startedTime"]
                and (i == 0 or g["startedTime"] < silver[i - 1]["startedTime"])
            ),
            None,
        )
        runs.append(
            Run(
                started_at=timestamp(start),
                silver=outcome(job),
                gold=outcome(match) if match else "not_run",
            )
        )
    silver_step, _ = batch("silver", silver, now)
    gold_step, success = batch("gold", gold, now)
    return silver_step, gold_step, runs, success


def publish(conn: Connection, success: dict | None) -> Step:
    start = end = None
    if success:
        start = timestamp(success["startedTime"]).replace(tzinfo=None)
        end = timestamp(success["finishedTime"]).replace(tzinfo=None)
    try:
        last, count = repository.publication(conn, start, end)
    except (SQLAlchemyError, ValueError):
        return Step(key="publish")
    if not success:
        return Step(key="publish", status="unknown", last_at=last)
    return Step(
        key="publish",
        status="ok" if count else "warning",
        last_at=last,
        row_count=count,
    )


def prometheus(base: HttpUrl, expression: str) -> list[dict]:
    query = urlencode({"query": expression})
    return pipeline.read_json(base, "/api/v1/query?" + query)["data"]["result"]


def samples(base: HttpUrl, expression: str, label: str) -> dict[str, float]:
    values = {}
    for row in prometheus(base, expression):
        value = float(row["value"][1])
        if isfinite(value):
            values[row["metric"][label]] = value
    return values


def lag_health(current: dict[str, float], minimum: dict[str, float]) -> list[Lag]:
    lags = []
    for key, label, group in LAG_GROUPS:
        lag = Lag(key=key, label=label)
        if group in current and group in minimum:
            lag.messages = int(current[group])
            lag.status = "delayed" if minimum[group] > 0 else "ok"
        lags.append(lag)
    return lags


def hdfs_health(base: HttpUrl) -> Hdfs:
    names = "|".join(("enshora_hdfs_up", *HDFS_METRICS.values()))
    values = samples(base, f'{{team="team02",__name__=~"{names}"}}', "__name__")
    if values.get("enshora_hdfs_up") != 1:
        return Hdfs()
    counts = {field: int(values[metric]) for field, metric in HDFS_METRICS.items()}
    status = "ok"
    if counts["missing_blocks"] > 0:
        status = "danger"
    elif any(count > 0 for count in counts.values()):
        status = "warning"
    return Hdfs(status=status, **counts)


def filesystem(base: HttpUrl, field: str) -> int:
    metric = (
        f'node_filesystem_{field}_bytes{{instance="192.168.0.173:9100",mountpoint="/"}}'
    )
    result = prometheus(base, f"last_over_time({metric}[5m])")
    return int(float(result[0]["value"][1]))


def minio(base: HttpUrl, token: SecretStr | None) -> tuple[int, int] | None:
    if not token or not token.get_secret_value():
        return None
    body = pipeline.read_bytes(
        base,
        "/minio/metrics/v3/system/drive",
        {"Authorization": f"Bearer {token.get_secret_value()}", "Accept": "text/plain"},
    )
    drives = {}
    for line in body.decode().splitlines():
        sample = re.fullmatch(
            r"minio_system_drive_(used|total)_bytes\{(.*)\}\s+(\S+)(?:\s+\d+)?", line
        )
        if not sample:
            continue
        field, labels, value = sample.groups()
        drive = re.search(r'(?:^|,)\s*drive="((?:\\.|[^"\\])*)"', labels)
        if drive:
            drives.setdefault(drive[1], {})[field] = int(float(value))
    pairs = [
        (d["used"], d["total"])
        for d in drives.values()
        if 0 <= d.get("used", -1) <= d.get("total", 0) and d.get("total", 0) > 0
    ]
    return max(pairs, key=lambda pair: pair[0] / pair[1])


def storage(key: str, label: str, values: tuple[int, int] | None) -> Storage:
    if not values or not 0 <= values[0] <= values[1] or values[1] == 0:
        return Storage(key=key, label=label)
    used, total = values
    percent = used * 100 / total
    status = "danger" if percent >= 80 else "warning" if percent >= 70 else "ok"
    return Storage(
        key=key,
        label=label,
        status=status,
        used_bytes=used,
        total_bytes=total,
        used_percent=percent,
    )


def load(settings: Settings, conn: Connection) -> Overview:
    now = datetime.now(UTC)
    yarn = settings.admin_yarn_url
    prom = settings.admin_prometheus_url
    urls = {url.host.split(".")[-1]: url for url in settings.admin_minio_urls}
    if not urls:
        urls = {"161": None, "162": None}
    with ThreadPoolExecutor(max_workers=8) as pool:
        sources = [
            pool.submit(fetch, connector, settings.admin_kafka_connect_url, service)
            for service in ("live", "user")
        ]
        raw = pool.submit(fetch, bronze, yarn)
        recent = pool.submit(fetch, history, yarn, now)
        disk = [
            pool.submit(fetch, filesystem, prom, field) for field in ("avail", "size")
        ]
        lag_now = pool.submit(fetch, samples, prom, LAG_QUERY, "consumergroup")
        lag_min = pool.submit(
            fetch,
            samples,
            prom,
            f"min_over_time(({LAG_QUERY})[5m:1m])",
            "consumergroup",
        )
        hdfs = pool.submit(fetch, hdfs_health, prom)
        nodes = {
            node: pool.submit(fetch, minio, url, settings.admin_minio_metrics_token)
            for node, url in urls.items()
            if node.isdigit()
        }

    states = [source.result() for source in sources]
    collect = Step(key="collect", last_at=now)
    if None not in states:
        collect.status = "ok" if all(states) else "failed"
    steps = [collect, raw.result() or Step(key="bronze")]
    runs = []
    result = recent.result()
    if result is None:
        steps.extend(Step(key=key) for key in ("silver", "gold", "publish"))
    else:
        silver, gold, runs, success = result
        steps.extend([silver, gold, publish(conn, success)])
    avail, size = [item.result() for item in disk]
    values = (size - avail, size) if size is not None and avail is not None else None
    storages = [storage("recording", "녹화 서버 .173", values)]
    storages.extend(
        storage(f"minio-{node}", f"MinIO 노트북 .{node}", item.result())
        for node, item in nodes.items()
    )
    return Overview(
        checked_at=now,
        steps=steps,
        runs=runs,
        runs_status="ok" if result else "unavailable",
        storages=storages,
        lags=lag_health(lag_now.result() or {}, lag_min.result() or {}),
        hdfs=hdfs.result() or Hdfs(),
    )
