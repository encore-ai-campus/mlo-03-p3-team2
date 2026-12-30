from __future__ import annotations

import argparse
import json
import logging
import os
import tempfile
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from typing import TypedDict
from urllib.error import HTTPError
from urllib.request import Request, urlopen

logger = logging.getLogger("connect_alert")

TIMEOUT = 10
WEBHOOK_PREFIX = "https://discord.com/api/webhooks/"
KST = timezone(timedelta(hours=9))


class State(TypedDict):
    failed: dict[str, list[int]]
    connect_failures: int
    connect_alerted: bool


def read_state(path: Path) -> State:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        failed = state["failed"]
        if (
            not isinstance(failed, dict)
            or any(
                not isinstance(ids, list) or any(type(i) is not int for i in ids)
                for ids in failed.values()
            )
            or type(state["connect_failures"]) is not int
            or state["connect_failures"] < 0
            or type(state["connect_alerted"]) is not bool
        ):
            raise ValueError
        return state
    except FileNotFoundError:
        pass
    except (ValueError, KeyError, TypeError):
        logger.warning("상태 파일이 깨져 빈 상태로 시작합니다.")
    return State(failed={}, connect_failures=0, connect_alerted=False)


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


def evaluate(response: dict | None, previous: State) -> tuple[list[str], State]:
    if response is None:
        count = previous["connect_failures"] + 1
        alert = count >= 2 and not previous["connect_alerted"]
        return (["🔴 Connect 응답 없음"] if alert else []), State(
            failed=previous["failed"],
            connect_failures=count,
            connect_alerted=previous["connect_alerted"] or alert,
        )

    messages = ["🟢 Connect 응답 복구"] if previous["connect_alerted"] else []
    failed: dict[str, list[int]] = {}
    for name, entry in response.items():
        status = entry["status"]
        connector = status["connector"]["state"]
        tasks = status["tasks"]
        if connector in ("STOPPED", "PAUSED"):
            continue
        ids = sorted(task["id"] for task in tasks if task["state"] == "FAILED")
        if ids or connector == "FAILED":
            failed[name] = ids
            if name not in previous["failed"]:
                reason = "커넥터 자체 실패" if connector == "FAILED" else ""
                if ids:
                    numbers = ", ".join(map(str, ids))
                    reason = (
                        f"{reason}, 실패 task: {numbers}"
                        if reason
                        else f"실패 task: {numbers}"
                    )
                messages.append(f"🔴 커넥터 멈춤: {name} ({reason})")
        elif name in previous["failed"]:
            if (
                connector == "RUNNING"
                and tasks
                and all(t["state"] == "RUNNING" for t in tasks)
            ):
                messages.append(f"🟢 커넥터 복구: {name}")
            else:
                failed[name] = previous["failed"][name]
    return messages, State(failed=failed, connect_failures=0, connect_alerted=False)


def fetch(url: str) -> dict:
    with urlopen(
        url.rstrip("/") + "/connectors?expand=status", timeout=TIMEOUT
    ) as reply:
        response = json.load(reply)
    if not isinstance(response, dict):
        raise TypeError
    return response


def send(url: str, messages: list[str]) -> None:
    payload = {"content": "\n".join(messages)[:1900], "allowed_mentions": {"parse": []}}
    request = Request(
        url,
        json.dumps(payload).encode("utf-8"),
        {
            "Content-Type": "application/json",
            "User-Agent": "DiscordBot (enshora-connect-alert, 1.0)",
        },
    )
    with urlopen(request, timeout=TIMEOUT) as reply:
        if not 200 <= reply.status < 300:
            raise HTTPError(url, reply.status, "", reply.headers, None)


def main() -> int:
    parser = argparse.ArgumentParser(description="Kafka Connect 상태를 확인합니다.")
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
        messages = ["🔔 커넥터 알림 시험"]
    else:
        path = Path(os.environ.get("STATE_DIRECTORY", ".state")) / "state.json"
        previous = read_state(path)
        try:
            response = fetch(os.environ.get("CONNECT_URL", "http://127.0.0.1:8083"))
            messages, state = evaluate(response, previous)
        except (OSError, HTTPException, ValueError, KeyError, TypeError) as exc:
            logger.warning("Connect 조회 실패 (%s)", type(exc).__name__)
            response = None
            messages, state = evaluate(None, previous)
        now = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
        messages = [f"{message} · {now}" for message in messages]
        if args.dry_run:
            print("\n".join(messages) or "보낼 알림 없음")
            for name, entry in (response or {}).items():
                status = entry["status"]
                tasks = ", ".join(f"{t['id']}={t['state']}" for t in status["tasks"])
                print(
                    f"{name}: {status['connector']['state']} (task: {tasks or '없음'})"
                )
            return 0

    result = 0
    try:
        if messages:
            send(url, messages)
    except (OSError, HTTPException, ValueError) as exc:
        code = f", HTTP {exc.code}" if isinstance(exc, HTTPError) else ""
        logger.error("디스코드 전송 실패 (%s%s)", type(exc).__name__, code)
        if not args.test:
            state = State(**{**previous, "connect_failures": state["connect_failures"]})
        result = 1
    if not args.test:
        save_state(path, state)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
