"""방송 Gold가 성공한 회차의 검색 Bronze와 Gold를 차례로 실행합니다."""

from __future__ import annotations

import logging
import os
import re
import signal
import subprocess
import time
from contextlib import suppress
from pathlib import Path
from types import FrameType

BROADCAST_UNIT = "enshora-gold-production.service"
BROADCAST_TAG = "enshora-gold-production"
SLOT_SECONDS = 30 * 60
CLEANUP_SECONDS = 120
MIN_START_SECONDS = 90
POLL_SECONDS = 10
YARN_BIN = os.getenv("YARN_BIN", "/opt/hadoop/bin/yarn")
SUBMIT = Path(__file__).with_name("submit.sh")
logger = logging.getLogger(__name__)


def broadcast_state() -> dict[str, str]:
    output = subprocess.check_output(
        [
            "systemctl",
            "show",
            "--timestamp=unix",
            "-p",
            "ActiveState,Result,ExecMainStartTimestamp,ExecMainExitTimestamp",
            BROADCAST_UNIT,
        ],
        timeout=10,
        text=True,
    )
    return dict(line.split("=", 1) for line in output.splitlines() if "=" in line)


def active_apps(tag: str) -> list[str]:
    output = subprocess.check_output(
        [
            YARN_BIN,
            "application",
            "-list",
            "-appStates",
            "NEW,NEW_SAVING,SUBMITTED,ACCEPTED,RUNNING",
            "-appTags",
            tag,
        ],
        timeout=15,
        text=True,
    )
    count = re.search(r"Total number of applications .*:\s*(\d+)", output)
    applications = re.findall(r"^\s*(application_\d+_\d+)\s", output, re.MULTILINE)
    if count is None or int(count[1]) != len(applications):
        raise RuntimeError("YARN 애플리케이션 목록을 확인할 수 없습니다.")
    return applications


def wait_for_broadcast(cutoff: int, deadline: int) -> bool:
    latest_start = deadline - MIN_START_SECONDS
    while time.time() < latest_start:
        state = broadcast_state()
        started = int(state.get("ExecMainStartTimestamp", "").removeprefix("@") or 0)
        ended = int(state.get("ExecMainExitTimestamp", "").removeprefix("@") or 0)
        if cutoff <= started <= ended < cutoff + SLOT_SECONDS:
            if state.get("ActiveState") == "failed":
                logger.warning("이번 회차 방송 Gold 실패로 검색어 집계를 건너뜁니다.")
                return False
            if (
                state.get("ActiveState") == "inactive"
                and state.get("Result") == "success"
                and not active_apps(BROADCAST_TAG)
            ):
                return time.time() < latest_start
        time.sleep(max(0, min(POLL_SECONDS, latest_start - time.time())))
    logger.warning("방송 Gold 완료를 기다리다 검색 작업 시작 시한이 지났습니다.")
    return False


def run_stage(job: str, cutoff: int, deadline: int) -> None:
    remaining = deadline - time.time()
    if remaining <= 0:
        raise TimeoutError("검색어 배치 실행 시한이 지났습니다.")
    logger.info("%s 제출", job)
    with subprocess.Popen(
        ["bash", str(SUBMIT), job, str(cutoff)], start_new_session=True
    ) as process:
        try:
            status = process.wait(timeout=remaining)
            if status:
                raise RuntimeError(f"{job} 실패 (종료 코드 {status})")
        finally:
            if process.poll() is None:
                # 제출 프로세스를 먼저 멈춰 정리 중에 같은 태그의 앱이 생성되지 않게 합니다.
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    with suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)


def stop_slot_apps(tag: str) -> None:
    for _ in range(3):
        applications = active_apps(tag)
        if not applications:
            return
        for application in applications:
            subprocess.run(
                [YARN_BIN, "application", "-kill", application],
                check=False,
                timeout=15,
            )
        time.sleep(2)
    if active_apps(tag):
        raise RuntimeError(f"검색 YARN 앱 종료를 확인하지 못했습니다 ({tag}).")


def run_cycle(cutoff: int) -> None:
    deadline = cutoff + SLOT_SECONDS - CLEANUP_SECONDS
    if not wait_for_broadcast(cutoff, deadline):
        return
    try:
        run_stage("bronze-search", cutoff, deadline)
        run_stage("gold-keywords", cutoff, deadline)
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt):
        stop_slot_apps(f"enshora-search-keywords-{cutoff}")
        raise


def stop_requested(_signum: int, _frame: FrameType | None) -> None:
    raise KeyboardInterrupt


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    signal.signal(signal.SIGTERM, stop_requested)
    cutoff = int(time.time()) // SLOT_SECONDS * SLOT_SECONDS
    try:
        run_cycle(cutoff)
    except (
        OSError,
        ValueError,
        RuntimeError,
        subprocess.SubprocessError,
        KeyboardInterrupt,
    ) as error:
        logger.error(
            "검색어 회차 %s 중단 (%s)", cutoff, str(error) or type(error).__name__
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
