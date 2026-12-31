from __future__ import annotations

import re
import sys
from http.client import HTTPException
from pathlib import Path
from unittest.mock import MagicMock, Mock, call
from urllib.error import HTTPError

import minio_alert as alert
import pytest

A, B = alert.DEFAULT_NODES.split(",")
HEALTHY = [alert.Result(node, 200, 200, 200) for node in (A, B)]
DOWN = [alert.Result(node, None, None, None) for node in (A, B)]
STAMP = r" · \d{4}-\d{2}-\d{2} \d{2}:\d{2} KST"


@pytest.fixture(autouse=True)
def path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("STATE_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", alert.WEBHOOK_PREFIX + "placeholder")
    monkeypatch.delenv("MINIO_NODES", raising=False)
    monkeypatch.delenv("ALERT_THRESHOLD", raising=False)
    monkeypatch.setattr(sys, "argv", ["minio_alert.py"])
    monkeypatch.setattr(alert, "urlopen", Mock(side_effect=AssertionError))
    return tmp_path / "state.json"


def test_healthy(path: Path) -> None:
    messages, state = alert.evaluate(HEALTHY, alert.read_state(path))
    assert messages == []
    assert state["node_failures"] == {A: 0, B: 0}
    assert state["write_failures"] == state["read_failures"] == 0
    mixed = [alert.Result(A, 200, 503, 503), HEALTHY[1]]
    assert alert.evaluate(mixed, state, 1) == ([], state)


def test_single_node_and_write_quorum(path: Path) -> None:
    results = [alert.Result(A, 200, 503, 200), DOWN[1]]
    messages, state = alert.evaluate(results, alert.read_state(path))
    assert messages == []
    assert state["node_failures"] == {A: 0, B: 1}
    assert state["write_failures"] == 1
    messages, state = alert.evaluate(results, state)
    assert messages == [
        "🔴 [MinIO] 노드 응답 없음: 192.168.0.162:9000",
        "🔴 [MinIO] 저장소 쓰기 불가 (쓰기 쿼럼 미충족)",
    ]
    messages, state = alert.evaluate(results, state)
    assert messages == []
    messages, state = alert.evaluate(HEALTHY, state)
    assert messages == [
        "🟢 [MinIO] 노드 복구: 192.168.0.162:9000",
        "🟢 [MinIO] 저장소 쓰기 복구",
    ]
    assert alert.evaluate(results, state)[0] == []


def test_total_outage(path: Path) -> None:
    messages, state = alert.evaluate(DOWN, alert.read_state(path))
    assert messages == []
    messages, state = alert.evaluate(DOWN, state)
    assert messages == [
        "🔴 [MinIO] 노드 응답 없음: 192.168.0.161:9000",
        "🔴 [MinIO] 노드 응답 없음: 192.168.0.162:9000",
        "🔴 [MinIO] 저장소 쓰기 불가 (쓰기 쿼럼 미충족)",
        "🔴 [MinIO] 저장소 읽기 불가 (전면 장애)",
    ]
    messages, state = alert.evaluate(HEALTHY, state)
    assert messages == [
        "🟢 [MinIO] 노드 복구: 192.168.0.161:9000",
        "🟢 [MinIO] 노드 복구: 192.168.0.162:9000",
        "🟢 [MinIO] 저장소 쓰기 복구",
        "🟢 [MinIO] 저장소 읽기 복구",
    ]
    assert alert.evaluate(HEALTHY, state) == ([], state)


@pytest.mark.parametrize("error", [OSError(), HTTPException(), ValueError()])
def test_probe(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    reply = MagicMock()
    reply.__enter__.return_value.status = 200
    request = Mock(side_effect=[reply, HTTPError(A, 503, "", {}, None), error])
    monkeypatch.setattr(alert, "urlopen", request)
    assert alert.probe(A) == alert.Result(A, 200, 503, None)
    assert request.call_args_list == [
        call(A + "/minio/health/" + endpoint, timeout=5)
        for endpoint in ("live", "cluster", "cluster/read")
    ]


@pytest.mark.parametrize("content", ["{", "null", "{}", '{"node_failures": []}'])
def test_invalid_state(path: Path, content: str) -> None:
    empty = alert.read_state(path)
    path.write_text(content, encoding="utf-8")
    assert alert.read_state(path) == empty
    _, state = alert.evaluate(DOWN, empty, 1)
    alert.save_state(path, state)
    assert alert.read_state(path) == state


def test_retry_outage_and_recovery(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(alert, "probe", Mock(side_effect=DOWN * 3 + HEALTHY * 2))
    send = Mock(side_effect=[OSError(), None, HTTPException(), None])
    monkeypatch.setattr(alert, "send", send)
    assert alert.main() == 0
    send.assert_not_called()
    assert alert.main() == 1
    state = alert.read_state(path)
    assert state["node_failures"] == {A: 2, B: 2}
    assert state["write_failures"] == state["read_failures"] == 2
    assert state["alerted_nodes"] == []
    assert not state["write_alerted"] and not state["read_alerted"]
    assert alert.main() == 0
    assert alert.main() == 1
    state = alert.read_state(path)
    assert state["alerted_nodes"] == [A, B]
    assert state["write_alerted"] and state["read_alerted"]
    assert state["write_failures"] == state["read_failures"] == 0
    assert alert.main() == 0
    assert alert.read_state(path)["alerted_nodes"] == []
    assert send.call_count == 4
    for attempt, icon in zip(send.call_args_list, ["🔴", "🔴", "🟢", "🟢"]):
        messages = attempt.args[1]
        assert len(messages) == 4
        assert all(re.fullmatch(icon + " .*" + STAMP, m) for m in messages)


def test_dry_run(
    path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    sys.argv.append("--dry-run")
    monkeypatch.delenv("DISCORD_WEBHOOK_URL")
    monkeypatch.setenv("MINIO_NODES", A + "/")
    monkeypatch.setenv("ALERT_THRESHOLD", "1")
    monkeypatch.setattr(alert, "probe", Mock(side_effect=[HEALTHY[0], DOWN[0]]))
    assert alert.main() == 0
    assert capsys.readouterr().out.splitlines() == [
        "보낼 알림 없음",
        "192.168.0.161:9000: live=200, cluster=200, read=200",
    ]
    assert alert.main() == 0
    assert "🔴 [MinIO] 노드 응답 없음" in capsys.readouterr().out
    assert not path.exists()


def test_webhook_test(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sys.argv.append("--test")
    monkeypatch.setattr(alert, "read_state", Mock(side_effect=AssertionError))
    send = Mock()
    monkeypatch.setattr(alert, "send", send)
    assert alert.main() == 0
    send.assert_called_once()
    (message,) = send.call_args.args[1]
    assert re.fullmatch(r"🔔 \[MinIO\] 저장소 장애 알림 연동 시험" + STAMP, message)
    assert not path.exists()


@pytest.mark.parametrize("threshold", ["0", "-1", "invalid"])
def test_invalid_threshold(monkeypatch: pytest.MonkeyPatch, threshold: str) -> None:
    monkeypatch.setenv("ALERT_THRESHOLD", threshold)
    assert alert.main() == 1


@pytest.mark.parametrize("url", ["", "https://example.org/"])
def test_invalid_webhook(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", url)
    assert alert.main() == 1
