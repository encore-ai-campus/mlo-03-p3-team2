from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from pydantic import HttpUrl
from sqlalchemy import text

from admin.analytics import pipeline
from admin.security import overview
from admin.tests import test_admin_api
from admin.tests.test_admin_api import login, signup

client = test_admin_api.client
PATH = "/api/admin/security/overview"


@pytest.fixture
def headers(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    settings = client.app.state.settings
    monkeypatch.setattr(settings, "admin_yarn_url", None)
    monkeypatch.setattr(settings, "admin_prometheus_url", None)
    signup(client)
    return login(client)


def test_requires_admin(client: TestClient) -> None:
    assert client.get(PATH).status_code == 401


def test_empty(client: TestClient, headers: dict[str, str]) -> None:
    response = client.get(PATH, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["gold_updated_at"] is None
    assert data["is_stale"] and not data["has_data"]
    assert set(data["summary"].values()) == {0}
    assert all(
        data[key] == [] for key in ("hourly", "services", "sids", "inbound_clients")
    )
    assert datetime.fromisoformat(data["checked_at"]).tzinfo == UTC
    assert [stage["status"] for stage in data["pipeline_status"]["stages"]] == [
        "unavailable"
    ] * 5


@pytest.mark.parametrize(
    ("start", "end", "status"),
    [
        ("2026-01-01", "2026-03-31", 200),
        ("2026-01-01", "2026-04-01", 422),
        ("2026-01-02", "2026-01-01", 422),
    ],
)
def test_date_range(
    client: TestClient, headers: dict[str, str], start: str, end: str, status: int
) -> None:
    response = client.get(
        PATH, params={"start_date": start, "end_date": end}, headers=headers
    )
    assert response.status_code == status
    if status == 422:
        assert response.json()["error"]["code"] == "INVALID_DATE_RANGE"


def test_aggregates_and_latest_update(
    client: TestClient, headers: dict[str, str]
) -> None:
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    with client.app.state.database.connect() as conn:
        conn.execute(
            text("""
                INSERT INTO admin_security_hourly
                  (event_date, hour_kst, target_service, alert_count, conn_count,
                   total_orig_bytes, total_resp_bytes, gold_updated_at)
                VALUES ('2026-01-01', 23, 'user', 3, 2, 10, 20, '2026-01-02 00:00:00'),
                       ('2026-01-01', 23, 'admin', 7, 1, 100, 200, '2026-01-02 00:00:00'),
                       ('2026-01-02', 0, 'user', 5, 1, 1, 2, '2026-01-02 00:00:00'),
                       ('2026-01-03', 0, 'user', 99, 99, 0, 0, :now)
                """),
            {"now": now},
        )
        conn.execute(
            text("""
                INSERT INTO admin_security_sid_daily
                  (event_date, sid, target_service, msg, alert_count, first_seen_at,
                   last_seen_at, gold_updated_at)
                VALUES ('2026-01-01', 1, 'user', 'a', 3, '2026-01-01 14:01:00.123456',
                        '2026-01-01 14:02:00', :now),
                       ('2026-01-02', 1, 'user', 'b', 5, '2026-01-01 15:01:00',
                        '2026-01-01 15:02:00', :now),
                       ('2026-01-01', 1, 'admin', 'a', 7, '2026-01-01 14:01:00',
                        '2026-01-01 14:02:00', :now)
                """),
            {"now": now},
        )
        conn.execute(
            text("""
                INSERT INTO admin_security_inbound_clients
                  (event_date, orig_h, conn_count, distinct_ports, total_orig_bytes,
                   total_resp_bytes, first_seen_at, last_seen_at, gold_updated_at)
                VALUES ('2026-01-01', '192.0.2.1', 2, 2, 3, 4, :now, :now, :now),
                       ('2026-01-02', '192.0.2.1', 1, 1, 5, 6, :now, :now, :now),
                       ('2026-01-01', '192.0.2.2', 99, 1, 0, 0, :now, :now, :now),
                       ('2026-01-02', '192.0.2.2', 10, 1, 0, 0, :now, :now, :now)
                """),
            {"now": now},
        )
        conn.commit()

    data = client.get(
        PATH,
        params={"start_date": "2026-01-01", "end_date": "2026-01-02"},
        headers=headers,
    ).json()
    assert data["has_data"] and not data["is_stale"]
    assert datetime.fromisoformat(data["gold_updated_at"]) == datetime.fromisoformat(
        now
    ).replace(tzinfo=UTC)
    assert data["summary"] == {
        "total_alerts": 15,
        "active_sids": 1,
        "external_clients": 2,
        "multi_port_clients": 1,
        "total_connections": 4,
    }
    assert data["hourly"][0] == {
        "event_date": "2026-01-01",
        "hour_kst": 23,
        "alert_count": 10,
        "conn_count": 3,
        "total_bytes": 330,
    }
    assert [row["hour_kst"] for row in data["hourly"]] == [23, 0]
    assert [row["target_service"] for row in data["services"]] == ["user", "admin"]
    assert data["sids"][0] == {
        "sid": 1,
        "target_service": "user",
        "msg": "b",
        "alert_count": 8,
        "first_seen_at": "2026-01-01T14:01:00.123456Z",
        "last_seen_at": "2026-01-01T15:02:00Z",
    }
    first, second = data["inbound_clients"]
    assert (first["orig_h"], first["distinct_ports"], first["conn_count"]) == (
        "192.0.2.1",
        2,
        3,
    )
    assert (first["orig_bytes"], first["resp_bytes"], second["distinct_ports"]) == (
        8,
        10,
        1,
    )
    assert datetime.fromisoformat(first["last_seen_at"]).tzinfo == UTC

    with client.app.state.database.connect() as conn:
        conn.execute(
            text(
                "UPDATE admin_security_hourly SET gold_updated_at = '2026-01-02 00:00:00'"
            )
        )
        conn.commit()
    empty_period = client.get(
        PATH,
        params={"start_date": "2026-02-01", "end_date": "2026-02-01"},
        headers=headers,
    ).json()
    assert empty_period["is_stale"] and not empty_period["has_data"]
    assert empty_period["gold_updated_at"] == "2026-01-02T00:00:00Z"


def test_external_failure_isolation(
    client: TestClient, headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = client.app.state.settings
    monkeypatch.setattr(settings, "admin_yarn_url", HttpUrl("http://yarn.invalid"))
    monkeypatch.setattr(
        settings, "admin_prometheus_url", HttpUrl("http://prom.invalid")
    )
    now = int(datetime.now(UTC).timestamp() * 1000)

    def read(base: HttpUrl, path: str) -> dict:
        query = parse_qs(urlsplit(path).query)
        if base.host == "prom.invalid":
            if query["query"] == [overview.SENSOR_QUERY]:
                raise OSError
            assert query["query"] == [overview.KAFKA_QUERY]
            return {
                "data": {
                    "result": [{"metric": {"topic": overview.TOPIC}, "value": [0, "2"]}]
                }
            }
        assert 86_390_000 <= now - int(query["startedTimeBegin"][0]) <= 86_410_000
        tag = query["applicationTags"][0]
        if tag == "enshora-security-bronze-v1":
            raise OSError
        states = {
            "enshora-security-silver-v1": ("RUNNING", "UNDEFINED"),
            "enshora-security-gold-v1": ("FINISHED", "SUCCEEDED"),
        }
        state, final = states[tag]
        return {
            "apps": {
                "app": [
                    {
                        "state": "FAILED",
                        "finalStatus": "FAILED",
                        "startedTime": now - 3000,
                    },
                    {
                        "state": state,
                        "finalStatus": final,
                        "startedTime": now - 2000,
                        "finishedTime": now - 1000,
                    },
                ]
            }
        }

    monkeypatch.setattr(pipeline, "read_json", read)
    response = client.get(PATH, headers=headers)
    assert response.status_code == 200
    stages = response.json()["pipeline_status"]["stages"]
    assert [(row["key"], row["status"]) for row in stages] == [
        ("sensor", "unavailable"),
        ("kafka", "ok"),
        ("bronze", "unavailable"),
        ("silver", "running"),
        ("gold", "ok"),
    ]
    assert datetime.fromisoformat(stages[-1]["last_at"]).tzinfo == UTC


@pytest.mark.parametrize(
    ("up", "increase", "status"),
    [(0, 5, "failed"), (1, 5, "ok"), (1, 0, "warning"), (1, None, "unavailable")],
)
def test_sensor_status(up: float, increase: float | None, status: str) -> None:
    assert overview.sensor_status(up, increase) == status
