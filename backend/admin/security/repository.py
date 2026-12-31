from datetime import date, datetime
from typing import Any

from sqlalchemy import Connection, text

from admin.security.schemas import as_utc

HOURLY = """
SELECT   event_date
       , hour_kst
       , SUM(alert_count) AS alert_count
       , SUM(conn_count) AS conn_count
       , SUM(total_orig_bytes + total_resp_bytes) AS total_bytes
FROM     admin_security_hourly
WHERE    event_date BETWEEN :start_date AND :end_date
GROUP BY event_date, hour_kst
ORDER BY event_date, hour_kst
"""
SERVICES = """
SELECT   target_service
       , SUM(alert_count) AS alert_count
       , SUM(conn_count) AS conn_count
       , SUM(total_orig_bytes + total_resp_bytes) AS total_bytes
FROM     admin_security_hourly
WHERE    event_date BETWEEN :start_date AND :end_date
GROUP BY target_service
ORDER BY alert_count DESC, conn_count DESC, target_service
"""
SIDS = """
SELECT   sid
       , target_service
       , MAX(msg) AS msg
       , SUM(alert_count) AS alert_count
       , MIN(first_seen_at) AS first_seen_at
       , MAX(last_seen_at) AS last_seen_at
FROM     admin_security_sid_daily
WHERE    event_date BETWEEN :start_date AND :end_date
GROUP BY sid, target_service
ORDER BY alert_count DESC, sid, target_service
"""
CLIENTS = """
SELECT   orig_h
       , SUM(conn_count) AS conn_count
       , MAX(distinct_ports) AS distinct_ports
       , SUM(total_orig_bytes) AS orig_bytes
       , SUM(total_resp_bytes) AS resp_bytes
       , MIN(first_seen_at) AS first_seen_at
       , MAX(last_seen_at) AS last_seen_at
FROM     admin_security_inbound_clients
WHERE    event_date BETWEEN :start_date AND :end_date
GROUP BY orig_h
ORDER BY CASE WHEN MAX(distinct_ports) >= 2 THEN 0 ELSE 1 END, conn_count DESC, orig_h
LIMIT    100
"""
CLIENT_COUNTS = """
SELECT   COUNT(DISTINCT orig_h) AS external_clients
       , COUNT(DISTINCT CASE WHEN distinct_ports >= 2 THEN orig_h END) AS multi_port_clients
FROM     admin_security_inbound_clients
WHERE    event_date BETWEEN :start_date AND :end_date
"""


def latest_update(conn: Connection) -> datetime | None:
    value = conn.execute(
        text("SELECT MAX(gold_updated_at) FROM admin_security_hourly")
    ).scalar_one()
    return as_utc(value) if value is not None else None


def read_period(conn: Connection, start_date: date, end_date: date) -> dict[str, Any]:
    params = {"start_date": start_date, "end_date": end_date}
    hourly = conn.execute(text(HOURLY), params).mappings().all()
    services = conn.execute(text(SERVICES), params).mappings().all()
    sids = conn.execute(text(SIDS), params).mappings().all()
    clients = conn.execute(text(CLIENTS), params).mappings().all()
    client_counts = conn.execute(text(CLIENT_COUNTS), params).mappings().one()
    return {
        "has_data": bool(hourly),
        "hourly": hourly,
        "services": services,
        "sids": sids,
        "inbound_clients": clients,
        "summary": {
            **client_counts,
            "total_alerts": sum(row["alert_count"] for row in hourly),
            "total_connections": sum(row["conn_count"] for row in hourly),
            "active_sids": len({row["sid"] for row in sids if row["alert_count"] > 0}),
        },
    }
