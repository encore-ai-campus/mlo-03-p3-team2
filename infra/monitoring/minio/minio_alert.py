from __future__ import annotations

import argparse
import json
import logging
import os
import tempfile
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from typing import NamedTuple, TypedDict
from urllib.error import HTTPError
from urllib.request import Request, urlopen

logger = logging.getLogger("minio_alert")

TIMEOUT = 5
DEFAULT_NODES = "http://192.168.0.161:9000,http://192.168.0.162:9000"
WEBHOOK_PREFIX = "https://discord.com/api/webhooks/"
KST = timezone(timedelta(hours=9))


class Result(NamedTuple):
    node: str
    live: int | None
    cluster: int | None
    read: int | None

    @property
    def label(self) -> str:
        host = self.node.split("://", 1)[-1].split("/", 1)[0]
        return host.rsplit("@", 1)[-1]


class State(TypedDict):
    node_failures: dict[str, int]
    alerted_nodes: list[str]
    write_failures: int
    write_alerted: bool
    read_failures: int
    read_alerted: bool


def read_state(path: Path) -> State:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        failures = state["node_failures"]
        nodes = state["alerted_nodes"]
        if not isinstance(failures, dict) or not isinstance(nodes, list):
            raise TypeError
        counts = [*failures.values(), state["write_failures"], state["read_failures"]]
        if (
            any(type(n) is not int or n < 0 for n in counts)
            or any(not isinstance(node, str) for node in nodes)
            or type(state["write_alerted"]) is not bool
            or type(state["read_alerted"]) is not bool
        ):
            raise ValueError
        return state
    except FileNotFoundError:
        pass
    except (ValueError, KeyError, TypeError):
        logger.warning("상태 파일이 깨져 빈 상태로 시작합니다.")
    return State(
        node_failures={},
        alerted_nodes=[],
        write_failures=0,
        write_alerted=False,
        read_failures=0,
        read_alerted=False,
    )


def save_state(path: Path, state: State) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temp = Path(file.name)
            file.write(json.dumps(state, ensure_ascii=False).encode("utf-8"))
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def fetch(url: str) -> int | None:
    try:
        with urlopen(url, timeout=TIMEOUT) as reply:
            return reply.status
    except HTTPError as exc:
        return exc.code
    except (OSError, HTTPException, ValueError):
        return None


def probe(node: str) -> Result:
    base = node + "/minio/health/"
    return Result(
        node,
        fetch(base + "live"),
        fetch(base + "cluster"),
        fetch(base + "cluster/read"),
    )


def evaluate(
    results: list[Result], previous: State, threshold: int = 2
) -> tuple[list[str], State]:
    messages = []

    def check(
        ok: bool, failures: int, alerted: bool, outage: str, recovery: str
    ) -> tuple[int, bool]:
        if ok:
            if alerted:
                messages.append(f"🟢 [MinIO] {recovery}")
            return 0, False
        failures += 1
        if failures >= threshold and not alerted:
            messages.append(f"🔴 [MinIO] {outage}")
            alerted = True
        return failures, alerted

    node_failures = {}
    alerted_nodes = []
    for result in results:
        node = result.node
        node_failures[node], alerted = check(
            result.live == 200,
            previous["node_failures"].get(node, 0),
            node in previous["alerted_nodes"],
            f"노드 응답 없음: {result.label}",
            f"노드 복구: {result.label}",
        )
        if alerted:
            alerted_nodes.append(node)

    write_failures, write_alerted = check(
        any(r.cluster == 200 for r in results),
        previous["write_failures"],
        previous["write_alerted"],
        "저장소 쓰기 불가 (쓰기 쿼럼 미충족)",
        "저장소 쓰기 복구",
    )
    read_failures, read_alerted = check(
        any(r.read == 200 for r in results),
        previous["read_failures"],
        previous["read_alerted"],
        "저장소 읽기 불가 (전면 장애)",
        "저장소 읽기 복구",
    )
    return messages, State(
        node_failures=node_failures,
        alerted_nodes=alerted_nodes,
        write_failures=write_failures,
        write_alerted=write_alerted,
        read_failures=read_failures,
        read_alerted=read_alerted,
    )


def send(url: str, messages: list[str]) -> None:
    payload = {"content": "\n".join(messages)[:1900], "allowed_mentions": {"parse": []}}
    request = Request(
        url,
        json.dumps(payload).encode("utf-8"),
        {
            "Content-Type": "application/json",
            "User-Agent": "DiscordBot (enshora-minio-alert, 1.0)",
        },
    )
    with urlopen(request, timeout=TIMEOUT) as reply:
        if not 200 <= reply.status < 300:
            raise HTTPError(url, reply.status, "", reply.headers, None)


def main() -> int:
    parser = argparse.ArgumentParser(description="MinIO 상태를 확인합니다.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run", action="store_true", help="판정과 상태만 출력합니다."
    )
    mode.add_argument("--test", action="store_true", help="시험 메시지를 보냅니다.")
    args = parser.parse_args()
    url = os.environ.get("DISCORD_WEBHOOK_URL", "")
    if not args.dry_run and not url.startswith(WEBHOOK_PREFIX):
        logger.error("DISCORD_WEBHOOK_URL에 디스코드 웹훅 주소를 설정하세요.")
        return 1

    if args.test:
        messages = ["🔔 [MinIO] 저장소 장애 알림 연동 시험"]
    else:
        try:
            threshold = int(os.environ.get("ALERT_THRESHOLD", "2"))
            if threshold < 1:
                raise ValueError
        except ValueError:
            logger.error("ALERT_THRESHOLD는 1 이상의 정수여야 합니다.")
            return 1
        nodes = os.environ.get("MINIO_NODES", DEFAULT_NODES).split(",")
        nodes = [node.strip().rstrip("/") for node in nodes if node.strip()]
        if not nodes:
            logger.error("MINIO_NODES에 노드 주소를 설정하세요.")
            return 1
        path = Path(os.environ.get("STATE_DIRECTORY", ".state")) / "state.json"
        previous = read_state(path)
        results = [probe(node) for node in dict.fromkeys(nodes)]
        messages, state = evaluate(results, previous, threshold)

    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    messages = [f"{message} · {now}" for message in messages]
    if args.dry_run:
        print("\n".join(messages) or "보낼 알림 없음")
        for r in results:
            print(f"{r.label}: live={r.live}, cluster={r.cluster}, read={r.read}")
        return 0

    result = 0
    try:
        if messages:
            send(url, messages)
    except (OSError, HTTPException, ValueError) as exc:
        code = f", HTTP {exc.code}" if isinstance(exc, HTTPError) else ""
        logger.error("디스코드 전송 실패 (%s%s)", type(exc).__name__, code)
        if not args.test:
            state["alerted_nodes"] = previous["alerted_nodes"]
            state["write_alerted"] = previous["write_alerted"]
            state["read_alerted"] = previous["read_alerted"]
        result = 1
    if not args.test:
        save_state(path, state)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
