from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from pydantic import HttpUrl, SecretStr
from sqlalchemy import text

from admin.analytics import overview, pipeline
from admin.tests import test_admin_api
from admin.tests.test_admin_api import login, signup

client = test_admin_api.client

PATH = "/api/admin/pipeline/overview"
TOKEN = "private-test-token"
METRICS_GROUP = "enshora-admin-realtime-v1-metrics-v2"
LISTS_GROUP = "enshora-admin-realtime-v1-lists-v2"
CURRENT_QUERY = (
    'sum by (consumergroup) (clamp_min(kafka_consumergroup_lag{team="team02"}, 0))'
)
MINIMUM_QUERY = f"min_over_time(({CURRENT_QUERY})[5m:1m])"
HDFS_QUERY = (
    '{team="team02",__name__=~"enshora_hdfs_up|enshora_hdfs_missing_blocks|'
    'enshora_hdfs_corrupt_blocks|enshora_hdfs_under_replicated_blocks|enshora_hdfs_dead_datanodes"}'
)


@pytest.fixture
def sources(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> dict:
    settings = client.app.state.settings
    settings.admin_yarn_url = settings.admin_kafka_connect_url = (
        settings.admin_prometheus_url
    ) = HttpUrl("http://internal")
    settings.admin_minio_urls = [
        HttpUrl(f"http://192.168.0.{n}:9000") for n in (161, 162)
    ]
    settings.admin_minio_metrics_token = SecretStr(TOKEN)
    start = int(datetime.now(UTC).timestamp() - 120) * 1000
    data = {
        "tasks": [{"state": "RUNNING"}],
        "bronze": {
            "apps": {
                "app": [
                    {
                        "state": "RUNNING",
                        "applicationTags": "other," + tag,
                        "startedTime": start + i,
                    }
                    for i, tag in enumerate(overview.TAGS)
                ]
            }
        },
        "jobs": {
            "apps": {
                "app": [
                    {
                        "name": overview.SILVER,
                        "startedTime": start - 2000,
                        "finishedTime": start - 1000,
                        "state": "FINISHED",
                        "finalStatus": "SUCCEEDED",
                    },
                    {
                        "name": overview.GOLD,
                        "startedTime": start,
                        "finishedTime": start + 500,
                        "state": "FINISHED",
                        "finalStatus": "SUCCEEDED",
                    },
                    {
                        "name": overview.SILVER,
                        "startedTime": start + 1000,
                        "finishedTime": start + 2000,
                        "state": "FINISHED",
                        "finalStatus": "FAILED",
                    },
                ]
            }
        },
        "avail": 301,
        "lag_now": {METRICS_GROUP: 0, LISTS_GROUP: 0},
        "lag_min": {METRICS_GROUP: 0, LISTS_GROUP: 0},
        "hdfs": {
            "enshora_hdfs_up": 1,
            "enshora_hdfs_missing_blocks": 0,
            "enshora_hdfs_corrupt_blocks": 0,
            "enshora_hdfs_under_replicated_blocks": 0,
            "enshora_hdfs_dead_datanodes": 0,
        },
        "start": start,
    }

    def read(base: HttpUrl, path: str) -> dict:
        if path.startswith("/connectors/"):
            return {"connector": {"state": "RUNNING"}, "tasks": data["tasks"]}
        params = parse_qs(urlsplit(path).query)
        if "query" in params:
            query = params["query"][0]
            if query in (CURRENT_QUERY, MINIMUM_QUERY, HDFS_QUERY):
                field, label = {
                    CURRENT_QUERY: ("lag_now", "consumergroup"),
                    MINIMUM_QUERY: ("lag_min", "consumergroup"),
                    HDFS_QUERY: ("hdfs", "__name__"),
                }[query]
                if data[field] is None:
                    raise OSError("http://internal")
                return {
                    "data": {
                        "result": [
                            {"metric": {label: key}, "value": [0, str(value)]}
                            for key, value in data[field].items()
                        ]
                    }
                }
            assert "node_filesystem_" in query
            value = data["avail"] if "avail_bytes" in query else 1000
            return {
                "data": {
                    "result": [{"value": [0, str(value)]}] if value is not None else []
                }
            }
        if "applicationTags" in params:
            return data["bronze"]
        if "startedTimeBegin" in params and "states" not in params:
            return data["jobs"]
        raise ValueError

    def metrics(base: HttpUrl, path: str, headers: dict) -> bytes:
        if base.host.endswith(".162"):
            raise OSError(TOKEN)
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        return rb"""minio_system_drive_total_bytes{drive="D:\\"} 1.9e+11
minio_system_drive_used_bytes{drive="D:\\"} 1e+11
minio_system_drive_used_bytes{pool="1",drive="C:\\a\"b"} 8e+10
minio_system_drive_total_bytes{drive="C:\\a\"b",pool="1"} 1e+11"""

    monkeypatch.setattr(pipeline, "read_json", read)
    monkeypatch.setattr(pipeline, "read_bytes", metrics)
    signup(client)
    data["headers"] = login(client)
    return data


def test_overview(client: TestClient, sources: dict) -> None:
    assert client.get(PATH).status_code == 401
    start = sources["start"]
    with client.app.state.database.connect() as conn:
        for offset in (0, 500, 501):
            conn.execute(
                text(
                    "INSERT INTO admin_analytics_results (metric_date,broadcast_key,gold_updated_at) VALUES ('2026-12-01',:key,:at)"
                ),
                {
                    "key": str(offset),
                    "at": overview.timestamp(start + offset).replace(tzinfo=None),
                },
            )
        conn.commit()
    response = client.get(PATH, headers=sources["headers"])
    assert (
        TOKEN not in response.text
        and "192.168." not in response.text
        and "internal" not in response.text
    )
    data = response.json()
    steps = data["steps"]
    assert [s["key"] for s in steps] == [
        "collect",
        "bronze",
        "silver",
        "gold",
        "publish",
    ]
    assert [s["status"] for s in steps] == ["ok", "running", "failed", "ok", "ok"]
    assert steps[0]["last_at"] == data["checked_at"]
    assert [datetime.fromisoformat(s["last_at"]) for s in steps[1:]] == [
        overview.timestamp(start + n) for n in (1, -1000, 500, 501)
    ]
    assert steps[-1]["row_count"] == 2
    assert [(r["silver"], r["gold"]) for r in data["runs"]] == [
        ("failed", "not_run"),
        ("succeeded", "succeeded"),
    ]
    assert [s["key"] for s in data["storages"]] == [
        "recording",
        "minio-161",
        "minio-162",
    ]
    assert [s["status"] for s in data["storages"]] == ["ok", "danger", "unavailable"]
    assert data["storages"][1]["used_bytes"] == 80000000000


@pytest.mark.parametrize(
    ("used", "status"),
    [(699, "ok"), (700, "warning"), (799, "warning"), (800, "danger")],
)
def test_threshold(used: int, status: str) -> None:
    assert overview.storage("recording", "test", (used, 1000)).status == status


def test_empty_and_failed_sources(client: TestClient, sources: dict) -> None:
    sources.update(tasks=[], avail=None, bronze={"apps": None})
    jobs = sources["jobs"]["apps"]["app"]
    jobs.pop()
    jobs[1]["finishedTime"] -= 7200000
    jobs[1]["startedTime"] -= 7200000
    data = client.get(PATH, headers=sources["headers"]).json()
    assert [s["status"] for s in data["steps"]] == [
        "failed",
        "failed",
        "ok",
        "delayed",
        "warning",
    ]
    assert data["steps"][-1]["row_count"] == 0
    assert data["runs"][0]["gold"] == "not_run"
    assert data["storages"][0]["status"] == "unavailable"
    sources["jobs"] = {"apps": None}
    data = client.get(PATH, headers=sources["headers"]).json()
    assert data["runs_status"] == "ok" and data["runs"] == []
    assert [s["status"] for s in data["steps"][2:]] == ["unknown"] * 3


def test_empty_yarn_apps(client: TestClient, sources: dict) -> None:
    sources.update(bronze={"apps": {}}, jobs={"apps": {}})
    data = client.get(PATH, headers=sources["headers"]).json()
    bronze = next(step for step in data["steps"] if step["key"] == "bronze")
    assert bronze["status"] == "failed"
    assert data["runs_status"] == "ok"
    assert data["runs"] == []


def test_recent_runs(client: TestClient, sources: dict) -> None:
    jobs = sources["jobs"]["apps"]["app"]
    for i in range(13):
        jobs.append(dict(jobs[0], startedTime=sources["start"] - 10000 - i * 1000))
    jobs[-1].update(
        state="RUNNING", finalStatus="UNDEFINED", startedTime=sources["start"] + 3000
    )
    data = client.get(PATH, headers=sources["headers"]).json()
    assert len(data["runs"]) == 12
    assert data["runs"][0]["silver"] == "running"
    assert [r["gold"] for r in data["runs"]] == [
        "not_run",
        "not_run",
        "succeeded",
        *(["not_run"] * 9),
    ]
    assert (
        datetime.fromisoformat(data["runs"][-1]["started_at"]).timestamp()
        == (sources["start"] - 18000) / 1000
    )
    sources["jobs"] = {}
    data = client.get(PATH, headers=sources["headers"]).json()
    assert data["runs_status"] == "unavailable"
    assert [s["status"] for s in data["steps"]] == [
        "ok",
        "running",
        "unavailable",
        "unavailable",
        "unavailable",
    ]


def test_unconfigured(client: TestClient) -> None:
    settings = client.app.state.settings
    settings.admin_minio_urls = []
    settings.admin_prometheus_url = settings.admin_yarn_url = (
        settings.admin_kafka_connect_url
    ) = None
    signup(client)
    data = client.get(PATH, headers=login(client)).json()
    assert data["runs_status"] == "unavailable"
    assert len(data["storages"]) == 3
    assert all(s["status"] == "unavailable" for s in data["steps"] + data["storages"])
    assert len(data["lags"]) == 6
    assert all(
        lag["status"] == "unavailable" and lag["messages"] is None
        for lag in data["lags"]
    )
    assert data["hdfs"] == overview.Hdfs().model_dump()


@pytest.mark.parametrize(
    ("current", "minimum", "status"),
    [(0, 0, "ok"), (8, 0, "ok"), (8, 2, "delayed"), (8, None, "unavailable")],
)
def test_lag_health(
    client: TestClient,
    sources: dict,
    current: int,
    minimum: int | None,
    status: str,
) -> None:
    sources["lag_now"][METRICS_GROUP] = current
    if minimum is None:
        del sources["lag_min"][METRICS_GROUP]
    else:
        sources["lag_min"][METRICS_GROUP] = minimum
    response = client.get(PATH, headers=sources["headers"])
    assert METRICS_GROUP not in response.text and LISTS_GROUP not in response.text
    lags = response.json()["lags"]
    assert [lag["key"] for lag in lags] == [
        "admin-metrics",
        "admin-lists",
        "search",
        "product-detail",
        "live-products",
        "video-broadcasts",
    ]
    assert lags[0] == {
        "key": "admin-metrics",
        "label": "관리자 실시간 통계",
        "status": status,
        "messages": current if minimum is not None else None,
    }
    assert lags[1]["status"] == "ok"
    assert all(lag["status"] == "unavailable" for lag in lags[2:])


@pytest.mark.parametrize(
    ("up", "missing", "corrupt", "status"),
    [
        (1, 0, 0, "ok"),
        (1, 2, 1, "danger"),
        (1, 0, 1, "warning"),
        (0, 0, 0, "unavailable"),
        (1, None, 0, "unavailable"),
        (None, None, None, "unavailable"),
    ],
)
def test_hdfs_health(
    client: TestClient,
    sources: dict,
    up: int | None,
    missing: int | None,
    corrupt: int | None,
    status: str,
) -> None:
    sources["hdfs"].update(
        enshora_hdfs_up=up,
        enshora_hdfs_missing_blocks=missing,
        enshora_hdfs_corrupt_blocks=corrupt,
    )
    sources["hdfs"] = (
        {key: value for key, value in sources["hdfs"].items() if value is not None}
        if up is not None
        else None
    )
    response = client.get(PATH, headers=sources["headers"])
    assert "internal" not in response.text
    hdfs = response.json()["hdfs"]
    assert hdfs["status"] == status
    if status == "unavailable":
        assert hdfs == overview.Hdfs().model_dump()
    else:
        assert hdfs == {
            "status": status,
            "missing_blocks": missing,
            "corrupt_blocks": corrupt,
            "under_replicated_blocks": 0,
            "dead_nodes": 0,
        }


def test_publish_failure(
    client: TestClient, sources: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object) -> None:
        raise overview.SQLAlchemyError()

    monkeypatch.setattr(overview.repository, "publication", fail)
    data = client.get(PATH, headers=sources["headers"]).json()
    assert [s["status"] for s in data["steps"][-2:]] == ["ok", "unavailable"]
