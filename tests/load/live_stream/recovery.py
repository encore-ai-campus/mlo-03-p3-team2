"""방송 중 백엔드를 재시작해 영상 중단 시간과 자동 복구 여부를 측정한다(S5).

python tests/load/live_stream/recovery.py --backend-dir <백엔드 폴더> --url <프론트 주소>
"""

import argparse
import asyncio
import logging
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from playwright.async_api import Page, async_playwright
from run import (
    HERE,
    VIEWER_ARGS,
    Row,
    collect,
    connect_sender,
    open_viewer,
    sender_chrome,
    start_broadcast,
    write_csv,
)

logger = logging.getLogger("live_stream")
Backend = subprocess.Popen[bytes]


def start_backend(options: argparse.Namespace) -> Backend:
    return subprocess.Popen(
        [options.python, "-m", "uvicorn", "app.main:app", "--port", str(options.backend_port)],
        cwd=options.backend_dir,
        env=os.environ | {"CORS_ALLOWED_ORIGINS": f'["{options.url}"]'},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip


async def wait_healthy(port: int) -> float:
    for _ in range(300):
        try:
            await asyncio.to_thread(
                urllib.request.urlopen, f"http://127.0.0.1:{port}/api/health", timeout=1
            )
            return time.time()
        except OSError:
            await asyncio.sleep(0.1)
    raise RuntimeError("백엔드가 시작되지 않았습니다.")


async def frames(pages: list[Page]) -> list[int]:
    """시청자별 누적 디코딩 프레임 수. 연결이 닫혔으면 0이다."""
    results = await asyncio.gather(*(collect(page, "") for page in pages))
    return [sum(row["frames"] or 0 for row in rows) for rows in results]


async def run_round(
    options: argparse.Namespace, number: int, output: Path
) -> tuple[Row, list[Row]]:
    backend = start_backend(options)
    timeline: list[Row] = []
    try:
        await wait_healthy(options.backend_port)
        async with async_playwright() as playwright:
            sender = await connect_sender(playwright, options.port)
            browser = await playwright.chromium.launch(
                channel="chrome", args=VIEWER_ARGS
            )
            publisher, watch_url = await start_broadcast(sender, options.url)
            pages: list[Page] = []
            recording_started = time.time()
            for _ in range(options.viewers):
                record_dir = output if options.record and not pages else None
                pages.append(await open_viewer(browser, watch_url, record_dir))
            await asyncio.sleep(options.settle)
            before = await frames(pages)
            await asyncio.sleep(1)
            previous = await frames(pages)
            playing_before = sum(b > a for a, b in zip(before, previous, strict=True))

            stopped_at = time.time()
            backend.kill()
            backend.wait()
            backend = start_backend(options)
            healthy = asyncio.create_task(wait_healthy(options.backend_port))
            last_playing = stopped_at
            while (now := time.time()) < stopped_at + options.seconds:
                current = await frames(pages)
                playing = sum(b > a for a, b in zip(previous, current, strict=True))
                timeline.append(
                    {
                        "round": number,
                        "seconds": round(now - stopped_at, 2),
                        "playing": playing,
                    }
                )
                if playing:
                    last_playing = now
                previous = current
                await asyncio.sleep(0.25)
            healthy_at = await healthy
            sender_status = await publisher.get_by_role("status").first.inner_text()

            # 자동 복구되지 않았을 때 다시 송출하고 새로 접속하면 재생되는지 확인한다.
            await publisher.close()
            publisher, new_url = await start_broadcast(sender, options.url)
            for page in pages:
                await page.goto(new_url, wait_until="domcontentloaded")
            await asyncio.sleep(8)
            first = await frames(pages)
            await asyncio.sleep(1)
            second = await frames(pages)
            row = {
                "mode": "p2p",
                "scenario": "s5",
                "round": number,
                "viewers": options.viewers,
                "playing_before": playing_before,
                "backend_down_s": round(healthy_at - stopped_at, 2),
                "video_stopped_after_s": round(last_playing - stopped_at, 2),
                "playing_at_end": timeline[-1]["playing"],
                "stopped_at_in_video_s": round(stopped_at - recording_started, 1),
                "is_auto_recovered": timeline[-1]["playing"] == options.viewers,
                "sender_status": sender_status,
                "playing_after_manual_restart": sum(
                    b > a for a, b in zip(first, second, strict=True)
                ),
            }
            await publisher.close()
            await pages[0].context.close()
            await browser.close()
            return row, timeline
    finally:
        backend.kill()
        backend.wait()


async def measure(options: argparse.Namespace, output: Path) -> None:
    summaries: list[Row] = []
    timelines: list[Row] = []
    for number in range(1, options.rounds + 1):
        summary, timeline = await run_round(options, number, output)
        summaries.append(summary)
        timelines.extend(timeline)
        logger.info("%s", summary)
        write_csv(output / "summary.csv", summaries)
        write_csv(output / "timeline.csv", timelines)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-dir", type=Path, required=True)
    parser.add_argument("--backend-port", type=int, default=8010)
    parser.add_argument("--python", default=sys.executable, help="백엔드용 Python")
    parser.add_argument("--url", default="http://192.168.0.20:5174")
    parser.add_argument("--sender", default="192.168.0.163")
    parser.add_argument("--port", type=int, default=9222)
    parser.add_argument("--viewers", type=int, default=5)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--settle", type=int, default=15)
    parser.add_argument(
        "--seconds", type=int, default=60, help="재시작 후 관찰 시간(초)"
    )
    parser.add_argument(
        "--record", action="store_true", help="첫 시청 화면 녹화(시연용)"
    )
    options = parser.parse_args()
    output = HERE / "results" / f"{datetime.now():%Y%m%d-%H%M%S}-s5"
    output.mkdir(parents=True)
    with sender_chrome(options.sender, options.port):
        asyncio.run(measure(options, output))
    logger.info("결과: %s", output)


if __name__ == "__main__":
    main()
