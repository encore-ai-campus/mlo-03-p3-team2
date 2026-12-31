from datetime import UTC, datetime, timedelta, timezone
from threading import Barrier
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
    today = (
        datetime.fromisoformat(data["checked_at"])
        .astimezone(timezone(timedelta(hours=9)))
        .date()
        .isoformat()
    )
    assert data["period"] == {"start_date": today, "end_date": today}
    assert data["summary"].pop("posture") == "unknown"
    assert set(data["summary"].values()) == {0}
    assert all(
        data[key] == [] for key in ("hourly", "services", "sids", "inbound_clients")
    )
    assert datetime.fromisoformat(data["checked_at"]).tzinfo == UTC
    assert data["pipeline_status"]["overall"] == "unknown"
    assert [stage["status"] for stage in data["pipeline_status"]["stages"]] == [
        "unknown"
    ] * 4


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
    else:
        assert response.json()["period"] == {"start_date": start, "end_date": end}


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
        "posture": "warning",
        "total_alerts": 15,
        "active_sids": 1,
        "external_clients": 2,
        "multi_port_clients": 1,
        "total_connections": 4,
    }
    assert [
        (
            row["event_date"],
            row["hour_kst"],
            row["target_service"],
            row["alert_count"],
            row["conn_count"],
            row["total_bytes"],
        )
        for row in data["hourly"]
    ] == [
        ("2026-01-01", 23, "admin", 7, 1, 300),
        ("2026-01-01", 23, "user", 3, 2, 30),
        ("2026-01-02", 0, "user", 5, 1, 3),
    ]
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
    assert all(row["alert_count"] is None for row in (first, second))
    assert datetime.fromisoformat(first["first_seen_at"]).tzinfo == UTC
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


@pytest.mark.parametrize(
    ("up", "snort", "kafka", "age", "overall", "expected"),
    [
        (
            "1",
            "5",
            "2",
            "3599",
            "healthy",
            (
                ("healthy", "최근 10분 연결 기록 5건"),
                ("healthy", "응답 정상"),
                ("healthy", "최근 10분 메시지 2건"),
                ("healthy", "59분 전 실행"),
            ),
        ),
        (
            "1",
            "0",
            "0",
            "3600",
            "degraded",
            (
                ("degraded", "최근 10분 연결 기록 없음"),
                ("healthy", "응답 정상"),
                ("degraded", "최근 10분 메시지 없음"),
                ("healthy", "1시간 전 실행"),
            ),
        ),
        (
            "0",
            "5",
            None,
            "3601",
            "degraded",
            (
                ("unknown", None),
                ("degraded", "응답 없음"),
                ("unknown", None),
                ("degraded", "1시간 전 실행"),
            ),
        ),
        (
            OSError,
            "5",
            "2",
            "7200",
            "degraded",
            (
                ("unknown", None),
                ("unknown", None),
                ("healthy", "최근 10분 메시지 2건"),
                ("degraded", "2시간 전 실행"),
            ),
        ),
        (
            "1",
            "NaN",
            "+Inf",
            "-Inf",
            "unknown",
            (
                ("unknown", None),
                ("healthy", "응답 정상"),
                ("unknown", None),
                ("unknown", None),
            ),
        ),
        (
            "1",
            None,
            "1",
            "0",
            "unknown",
            (
                ("unknown", None),
                ("healthy", "응답 정상"),
                ("healthy", "최근 10분 메시지 1건"),
                ("healthy", "0분 전 실행"),
            ),
        ),
    ],
)
def test_pipeline_status(
    client: TestClient,
    headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    up: str | type[OSError],
    snort: str | None,
    kafka: str | None,
    age: str,
    overall: str,
    expected: tuple[tuple[str, str | None], ...],
) -> None:
    settings = client.app.state.settings
    monkeypatch.setattr(settings, "admin_yarn_url", HttpUrl("http://yarn.invalid"))
    monkeypatch.setattr(
        settings, "admin_prometheus_url", HttpUrl("http://prom.invalid")
    )
    values = {
        'up{job="team02",component="ids-fluent-bit"}': up,
        'sum(increase(fluentbit_input_records_total{job="team02",component="ids-fluent-bit",name="snort_conn"}[10m]))': snort,
        'sum(increase(kafka_topic_partition_current_offset{team="team02",topic="enshora.security.network.v1"}[10m]))': kafka,
        'min(enshora_spark_app_last_age_seconds{app_name="Enshora Security Gold"})': age,
    }
    ready = Barrier(4, timeout=3)

    def read(base: HttpUrl, path: str) -> dict:
        assert base.host == "prom.invalid"
        assert urlsplit(path).path == "/api/v1/query"
        value = values[parse_qs(urlsplit(path).query)["query"][0]]
        ready.wait()
        if value is OSError:
            raise OSError
        return {"data": {"result": [] if value is None else [{"value": [0, value]}]}}

    monkeypatch.setattr(pipeline, "read_json", read)
    response = client.get(PATH, headers=headers)
    assert response.status_code == 200
    keys = ("snort", "fluent_bit", "kafka", "spark_gold")
    labels = ("haproxy-01 Snort 3", "Fluent Bit", "Kafka", "Spark Gold")
    assert response.json()["pipeline_status"] == {
        "overall": overall,
        "stages": [
            {
                "key": key,
                "label": label,
                "status": status,
                "detail": detail or "상태를 조회할 수 없음",
            }
            for key, label, (status, detail) in zip(keys, labels, expected, strict=True)
        ],
    }
    assert response.json()["summary"]["posture"] == "unknown"


@pytest.mark.parametrize(
    ("age", "kafka", "expected"),
    [
        (59, "2", "normal"),
        (59, None, "unknown"),
        (59, "0", "warning"),
        (61, "2", "warning"),
        (61, None, "warning"),
    ],
)
def test_posture_without_alerts(
    client: TestClient,
    headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    age: int,
    kafka: str | None,
    expected: str,
) -> None:
    now = datetime.now(UTC)
    with client.app.state.database.connect() as conn:
        conn.execute(
            text("""
                INSERT INTO admin_security_hourly
                  (event_date, hour_kst, target_service, alert_count, conn_count,
                   total_orig_bytes, total_resp_bytes, gold_updated_at)
                VALUES ('2026-01-01', 0, 'user', 0, 1, 0, 0, :updated)
                """),
            {"updated": (now - timedelta(minutes=age)).strftime("%Y-%m-%d %H:%M:%S")},
        )
        conn.commit()

    def read(base: HttpUrl, query: str) -> list[dict]:
        value = kafka if query == overview.KAFKA_QUERY else "1"
        return [] if value is None else [{"value": [0, value]}]

    monkeypatch.setattr(
        client.app.state.settings,
        "admin_prometheus_url",
        HttpUrl("http://prom.invalid"),
    )
    monkeypatch.setattr(overview, "prometheus", read)
    response = client.get(PATH, headers=headers, params={"end_date": "2026-01-01"})
    assert response.status_code == 200
    assert response.json()["summary"]["posture"] == expected
