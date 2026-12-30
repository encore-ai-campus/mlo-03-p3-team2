import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError

import connect_alert as alert
import pytest


def response(connector: str, *tasks: str) -> dict:
    return {
        "상품": {
            "status": {
                "connector": {"state": connector},
                "tasks": [{"id": i, "state": state} for i, state in enumerate(tasks)],
            }
        }
    }


@pytest.fixture
def state_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("STATE_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", alert.WEBHOOK_PREFIX + "비밀")
    monkeypatch.setattr("sys.argv", ["connect_alert.py"])
    return tmp_path / "state.json"


def test_failure_and_recovery(state_path: Path) -> None:
    messages, failed = alert.evaluate(
        response("RUNNING", "FAILED"), alert.read_state(state_path)
    )
    assert len(messages) == 1 and "실패 task: 0" in messages[0]
    messages, changed = alert.evaluate(response("RUNNING", "RUNNING", "FAILED"), failed)
    assert messages == [] and changed["failed"] == {"상품": [1]}
    messages, recovered = alert.evaluate(response("RUNNING", "RUNNING"), changed)
    assert len(messages) == 1 and "커넥터 복구" in messages[0]
    assert recovered["failed"] == {}
    assert alert.evaluate(response("RUNNING", "RUNNING"), recovered)[0] == []
    messages, _ = alert.evaluate(response("FAILED"), recovered)
    assert "커넥터 자체 실패" in messages[0]


@pytest.mark.parametrize(
    "current", [response("STOPPED", "FAILED"), response("PAUSED", "FAILED"), {}]
)
def test_removed_or_stopped(state_path: Path, current: dict) -> None:
    initial = alert.read_state(state_path)
    _, failed = alert.evaluate(response("FAILED"), initial)
    assert alert.evaluate(current, failed) == ([], initial)
    assert alert.evaluate(current, initial) == ([], initial)


@pytest.mark.parametrize(
    "current",
    [
        response("UNASSIGNED", "RUNNING"),
        response("RUNNING", "RESTARTING"),
        response("RUNNING"),
    ],
)
def test_wait_for_recovery(state_path: Path, current: dict) -> None:
    _, failed = alert.evaluate(
        response("RUNNING", "FAILED"), alert.read_state(state_path)
    )
    assert alert.evaluate(current, failed) == ([], failed)


def test_connect_outage(state_path: Path) -> None:
    _, state = alert.evaluate(
        response("RUNNING", "FAILED"), alert.read_state(state_path)
    )
    for count in range(1, 4):
        messages, state = alert.evaluate(None, state)
        assert messages == (["🔴 Connect 응답 없음"] if count == 2 else [])
        assert state["connect_failures"] == count
        assert state["failed"] == {"상품": [0]}
    messages, state = alert.evaluate(response("RUNNING", "FAILED"), state)
    assert messages == ["🟢 Connect 응답 복구"]
    assert state["connect_failures"] == 0 and not state["connect_alerted"]


@pytest.mark.parametrize("outage", [False, True])
def test_retry(
    state_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    outage: bool,
) -> None:
    batches: list[list[str]] = []

    def fetch(url: str) -> dict:
        if outage:
            raise TimeoutError
        return response("RUNNING", "FAILED")

    def send(url: str, messages: list[str]) -> None:
        batches.append(messages)
        if len(batches) == 1:
            raise HTTPError(url, 429, url, None, None)

    monkeypatch.setattr(alert, "fetch", fetch)
    monkeypatch.setattr(alert, "send", send)
    if outage:
        assert alert.main() == 0
    assert alert.main() == 1
    state = alert.read_state(state_path)
    assert state["failed"] == {} and not state["connect_alerted"]
    assert state["connect_failures"] == (2 if outage else 0)
    assert "HTTPError, HTTP 429" in caplog.text
    assert "비밀" not in caplog.text and alert.WEBHOOK_PREFIX not in caplog.text
    assert alert.main() == 0
    state = alert.read_state(state_path)
    assert state["connect_alerted"] if outage else state["failed"] == {"상품": [0]}
    assert alert.main() == 0 and len(batches) == 2


def test_dry_run(
    state_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    monkeypatch.delenv("DISCORD_WEBHOOK_URL")
    monkeypatch.setattr("sys.argv", ["connect_alert.py", "--dry-run"])
    monkeypatch.setattr(alert, "fetch", lambda url: response("RUNNING", "FAILED"))
    state_path.write_bytes(
        b'{"failed":{},"connect_failures":0,"connect_alerted":false}'
    )
    before = state_path.read_bytes()
    assert alert.main() == 0
    output = capsys.readouterr().out
    assert "커넥터 멈춤" in output and "상품: RUNNING (task: 0=FAILED)" in output
    assert state_path.read_bytes() == before


def test_corrupt_state(state_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    state_path.write_bytes(b"{")
    assert alert.read_state(state_path) == alert.State(
        failed={},
        connect_failures=0,
        connect_alerted=False,
    )
    assert "상태 파일이 깨져" in caplog.text


def test_http_end_to_end(state_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    posts: list[tuple[str, str, dict]] = []
    current = response("RUNNING", "FAILED")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != "/connectors?expand=status":
                self.send_error(404)
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(current).encode())

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            posts.append((self.path, self.headers["User-Agent"], json.loads(body)))
            self.send_response(204)
            self.end_headers()

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        base = f"http://127.0.0.1:{server.server_port}"
        monkeypatch.setenv("CONNECT_URL", base)
        monkeypatch.setenv("DISCORD_WEBHOOK_URL", base + "/webhook")
        monkeypatch.setattr(alert, "WEBHOOK_PREFIX", base + "/")
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            assert alert.main() == 0
            assert alert.main() == 0
            current = response("RUNNING", "RUNNING")
            assert alert.main() == 0
            assert len(posts) == 2
            path, agent, payload = posts[0]
            assert (
                path == "/webhook"
                and agent == "DiscordBot (enshora-connect-alert, 1.0)"
            )
            assert payload["allowed_mentions"] == {"parse": []}
            assert "커넥터 멈춤" in payload["content"]
            assert "커넥터 복구" in posts[1][2]["content"]
            assert alert.read_state(state_path)["failed"] == {}
        finally:
            server.shutdown()
            thread.join()
