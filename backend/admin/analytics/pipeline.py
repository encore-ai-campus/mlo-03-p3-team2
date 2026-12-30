import json
from collections.abc import Callable
from datetime import UTC, datetime
from http.client import HTTPException
from typing import Any, Literal
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from pydantic import BaseModel, Field, HttpUrl

from admin.analytics.schemas import Source

MAX_RESPONSE_BYTES = 2_000_000


class SparkRun(BaseModel):
    application_id: str
    name: str
    started_at_ms: int
    is_completed: bool


class PipelineSource(BaseModel):
    source: Source
    status: Literal["ok", "not_configured", "unavailable"]
    checked_at: datetime | None = None
    metrics: dict[str, int] = Field(default_factory=dict)
    applications: list[SparkRun] = Field(default_factory=list)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        return None


def read_json(base: HttpUrl, path: str) -> Any:
    return json.loads(read_bytes(base, path, {"Accept": "application/json"}))


def read_bytes(base: HttpUrl, path: str, headers: dict[str, str]) -> bytes:
    request = Request(str(base).rstrip("/") + path, headers=headers)
    with build_opener(ProxyHandler({}), NoRedirect()).open(
        request, timeout=2
    ) as response:
        body = response.read(MAX_RESPONSE_BYTES + 1)
    if len(body) > MAX_RESPONSE_BYTES:
        raise ValueError("수집 응답 크기 초과")
    return body


def hdfs(base: HttpUrl) -> dict:
    query = urlencode({"qry": "Hadoop:service=NameNode,name=NameNodeInfo"})
    info = read_json(base, f"/jmx?{query}")["beans"][0]
    return {
        "metrics": {
            "capacity_bytes": info["Total"],
            "used_bytes": info["Used"],
            "free_bytes": info["Free"],
            "live_nodes": len(json.loads(info["LiveNodes"])),
        }
    }


def yarn(base: HttpUrl) -> dict:
    info = read_json(base, "/ws/v1/cluster/metrics")["clusterMetrics"]
    return {
        "metrics": {
            "active_nodes": info["activeNodes"],
            "total_nodes": info["totalNodes"],
            "running_apps": info["appsRunning"],
            "pending_apps": info["appsPending"],
            "failed_apps": info["appsFailed"],
        }
    }


def spark(base: HttpUrl) -> dict:
    apps = read_json(base, "/api/v1/applications?limit=20")
    if not isinstance(apps, list):
        raise TypeError("Spark 실행 이력 응답 형식 오류")
    runs = []
    for app in apps:
        attempt = max(app["attempts"], key=lambda run: run["startTimeEpoch"])
        runs.append(
            SparkRun(
                application_id=app["id"],
                name=app["name"],
                started_at_ms=attempt["startTimeEpoch"],
                is_completed=attempt["completed"],
            )
        )
    return {
        "applications": sorted(runs, key=lambda run: run.started_at_ms, reverse=True)
    }


def collect(
    source: Source, base: HttpUrl | None, read: Callable[[HttpUrl], dict]
) -> PipelineSource:
    if base is None:
        return PipelineSource(source=source, status="not_configured")
    try:
        data = read(base)
        return PipelineSource(
            source=source, status="ok", checked_at=datetime.now(UTC), **data
        )
    except (OSError, HTTPException, KeyError, TypeError, ValueError, IndexError):
        return PipelineSource(
            source=source, status="unavailable", checked_at=datetime.now(UTC)
        )
