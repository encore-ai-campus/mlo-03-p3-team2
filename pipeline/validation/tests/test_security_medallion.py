import json
import os
import shutil
from importlib.util import find_spec
from pathlib import Path
from unittest import TestCase, main, skipUnless
from unittest.mock import patch

from topics import RAW_TOPICS, SECURITY_NETWORK_TOPIC

# 로컬 환경변수와 무관하게 기본 설정으로 불러옵니다.
with patch.dict(os.environ, clear=True):
    import security_bronze
    import security_gold
    import security_silver

JAVA_BIN = Path(os.getenv("JAVA_HOME", "")) / "bin"


class SecurityMedallionTest(TestCase):
    def test_gold_defaults(self) -> None:
        self.assertEqual(security_gold.SILVER_PATH, "/silver/enshora/security")
        self.assertEqual(security_gold.GOLD_PATH, "/gold/enshora/security")

    def test_silver_defaults(self) -> None:
        self.assertEqual(security_silver.BRONZE_PATH, "/bronze/enshora/security")
        self.assertEqual(security_silver.SILVER_PATH, "/silver/enshora/security")
        self.assertEqual(security_silver.HAPROXY_IP, "192.168.0.164")

    def test_defaults(self) -> None:
        self.assertEqual(security_bronze.TOPIC, SECURITY_NETWORK_TOPIC)
        self.assertEqual(security_bronze.TRIGGER_MODE, "available-now")
        self.assertNotIn(SECURITY_NETWORK_TOPIC, RAW_TOPICS)

    @skipUnless(
        find_spec("pyspark") and find_spec("pyspark.core"),
        "로컬 실행용 PySpark가 설치되지 않았습니다.",
    )
    @skipUnless(
        shutil.which("java") or shutil.which("java", path=str(JAVA_BIN)),
        "Java를 찾을 수 없습니다.",
    )
    def test_transform_bronze(self) -> None:
        from pyspark.sql import SparkSession

        spark = (
            SparkSession.builder.master("local[1]")
            .appName("Enshora Security Bronze Test")
            .config("spark.ui.enabled", "false")
            .getOrCreate()
        )
        self.addCleanup(spark.stop)

        # Kafka처럼 원문을 바이너리로 전달합니다. NULL 메시지는 제외합니다.
        messages = [
            '{"sensor":"haproxy-01","log_type":"alert"}',
            '{"sensor":"haproxy-01","log_type":"conn"}',
            '{"log_type":"other"}',
        ]
        raw_df = spark.createDataFrame(
            list(enumerate([*messages, None])), ["offset", "payload"]
        ).selectExpr(
            f"'{SECURITY_NETWORK_TOPIC}' AS topic",
            "2 AS partition",
            "offset",
            "current_timestamp() AS timestamp",
            "CAST(payload AS BINARY) AS value",
        )
        bronze = security_bronze.transform_bronze(raw_df)
        rows = bronze.orderBy("kafka_offset").collect()

        self.assertEqual([row.value for row in rows], messages)
        self.assertEqual([row.log_type for row in rows], ["alert", "conn", "unknown"])
        self.assertEqual(
            [row.sensor for row in rows], ["haproxy-01", "haproxy-01", "unknown"]
        )
        for offset, row in enumerate(rows):
            self.assertEqual(row.topic, SECURITY_NETWORK_TOPIC)
            self.assertEqual(row.kafka_partition, 2)
            self.assertEqual(row.kafka_offset, offset)
            self.assertIsNotNone(row.kafka_timestamp)
            self.assertIsNotNone(row.ingested_at)
            self.assertIsNotNone(row.ingest_date)

    @skipUnless(
        find_spec("pyspark") and find_spec("pyspark.core"),
        "로컬 실행용 PySpark가 설치되지 않았습니다.",
    )
    @skipUnless(
        shutil.which("java") or shutil.which("java", path=str(JAVA_BIN)),
        "Java를 찾을 수 없습니다.",
    )
    def test_transform_silver(self) -> None:
        from pyspark.sql import SparkSession

        spark = (
            SparkSession.builder.master("local[1]")
            .appName("Enshora Security Silver Test")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.session.timeZone", "Asia/Seoul")
            .getOrCreate()
        )
        self.addCleanup(spark.stop)

        # 같은 오프셋의 경보는 나중에 수집한 메시지만 남습니다.
        alert = {
            "@timestamp": "2026-01-01T16:20:30Z",
            "sid": 1001,
            "msg": "탐지",
            "dst_addr": "192.168.0.167",
            "dst_port": 8000,
        }
        rows = [
            (0, "alert", json.dumps({**alert, "msg": "이전"}), 1),
            (0, "alert", json.dumps(alert), 2),
            (1, "alert", json.dumps({**alert, "dst_port": 8100}), 3),
            (2, "alert", json.dumps({**alert, "dst_addr": "192.168.0.173"}), 4),
            (3, "alert", "invalid", 5),
        ]
        proxy = "192.168.0.164"
        endpoints = [
            (proxy, "192.168.0.167", 8000),
            (proxy, "192.168.0.168", 8200),
            (proxy, "192.168.0.173", 8000),
            (proxy, "192.168.0.165", 80),
            ("10.0.0.1", proxy, 443),
            ("fe80::1", proxy, 443),
            (proxy, "224.0.0.252", 80),
            (proxy, "FF02::1", 80),
            ("239.1.1.1", proxy, 443),
            (proxy, "192.168.0.167", 5353),
            (proxy, "192.168.0.167", 5355),
        ]
        for offset, (src, dst, port) in enumerate(endpoints, start=4):
            conn = {
                "id.orig_h": src,
                "id.orig_p": 12345,
                "id.resp_h": dst,
                "id.resp_p": port,
                "ts": 1700000000.5,
            }
            rows.append((offset, "conn", json.dumps(conn), offset))

        bronze = spark.createDataFrame(
            rows, ["kafka_offset", "log_type", "value", "arrival"]
        ).selectExpr(
            "*",
            "0 AS kafka_partition",
            "'haproxy-01' AS sensor",
            "timestamp_seconds(arrival) AS ingested_at",
            "timestamp_seconds(0) AS kafka_timestamp",
        )
        alerts = security_silver.transform_alerts(bronze).orderBy("kafka_offset")
        alerts = alerts.selectExpr("*", "CAST(event_ts AS STRING) AS kst").collect()
        self.assertEqual([r.target_service for r in alerts], ["user", "admin", "live"])
        self.assertEqual(alerts[0].kst, "2026-01-02 01:20:30")
        self.assertEqual(str(alerts[0].event_date), "2026-01-02")
        self.assertEqual(alerts[0].sid, 1001)
        self.assertEqual(alerts[0].msg, "탐지")

        connections = security_silver.transform_connections(bronze)
        results = connections.orderBy("kafka_offset").collect()
        self.assertEqual(
            [(r.orig_h, r.resp_h, r.resp_p) for r in results], endpoints[:5]
        )
        self.assertEqual(results[0].orig_p, 12345)
        self.assertEqual([r.direction for r in results], ["backend"] * 4 + ["inbound"])
        self.assertEqual(
            [r.target_service for r in results],
            ["user", "video", "live", "frontend", "edge"],
        )

    @skipUnless(
        find_spec("pyspark") and find_spec("pyspark.core"),
        "로컬 실행용 PySpark가 설치되지 않았습니다.",
    )
    @skipUnless(
        shutil.which("java") or shutil.which("java", path=str(JAVA_BIN)),
        "Java를 찾을 수 없습니다.",
    )
    def test_transform_gold(self) -> None:
        from pyspark.sql import SparkSession

        spark = (
            SparkSession.builder.master("local[1]")
            .appName("Enshora Security Gold Test")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.session.timeZone", "Asia/Seoul")
            .getOrCreate()
        )
        self.addCleanup(spark.stop)

        # 한국 시각 9시에는 경보만, 10시에는 둘 다, 11시에는 연결만 있습니다.
        alerts = spark.createDataFrame([(3600,), (0,)], ["seconds"]).selectExpr(
            "timestamp_seconds(seconds) AS event_ts",
            "DATE '1970-01-01' AS event_date",
            "1001 AS sid",
            "'탐지' AS msg",
            "'user' AS target_service",
        )
        connections = spark.createDataFrame(
            [
                (3600, "backend", "user", 8000, None, None),
                (7200, "inbound", "edge", 443, 10, 100),
                (7210, "inbound", "edge", 443, 20, 200),
                (7220, "inbound", "edge", 80, 30, 300),
                (7230, "other", "edge", 8080, 40, 400),
            ],
            [
                "seconds",
                "direction",
                "target_service",
                "resp_p",
                "orig_bytes",
                "resp_bytes",
            ],
        ).selectExpr(
            "*",
            "timestamp_seconds(seconds) AS event_ts",
            "DATE '1970-01-01' AS event_date",
            "'10.0.0.1' AS orig_h",
        )

        hourly = security_gold.make_hourly_summary(alerts, connections)
        self.assertEqual(
            [row[1:] for row in hourly.orderBy("hour_kst").collect()],
            [
                (9, "user", 1, 0, 0, 0),
                (10, "user", 1, 1, 0, 0),
                (11, "edge", 0, 3, 60, 600),
            ],
        )

        daily = security_gold.make_sid_daily(alerts)
        rules = daily.selectExpr(
            "sid",
            "msg",
            "target_service",
            "alert_count",
            "unix_seconds(first_seen_at)",
            "unix_seconds(last_seen_at)",
        ).collect()
        self.assertEqual(rules, [(1001, "탐지", "user", 2, 0, 3600)])

        inbound = security_gold.make_inbound_clients(connections)
        clients = inbound.selectExpr(
            "orig_h",
            "conn_count",
            "distinct_ports",
            "total_orig_bytes",
            "total_resp_bytes",
            "unix_seconds(first_seen_at)",
            "unix_seconds(last_seen_at)",
        ).collect()
        self.assertEqual(clients, [("10.0.0.1", 3, 2, 60, 600, 7200, 7220)])


if __name__ == "__main__":
    main()
