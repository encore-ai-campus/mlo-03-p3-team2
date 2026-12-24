"""P2P와 MediaMTX 라이브 영상의 시청자 수별 송출 부하와 시청 품질을 측정한다.

python tests/load/live_stream/run.py --stages 1 --rounds 1 --seconds 30
"""

import argparse
import asyncio
import csv
import logging
import statistics
import subprocess
import time
from base64 import b64encode
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import psutil
from playwright.async_api import Browser, BrowserContext, Page, async_playwright

HERE = Path(__file__).parent
REMOTE_DIR = r"C:\enshora-loadtest"
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8"]
HOST_FIELDS = (
    "cpu_pct", "chrome_cpu_pct", "vm_cpu_pct", "taskmgr_cpu_pct",
    "mem_used_mb", "tx_mbps", "rx_mbps",
)  # fmt: skip
MEDIA_PATH = "loadtest"
VIEWER_ARGS = [
    "--autoplay-policy=no-user-gesture-required",
    # 스크립트가 띄운 테스트 페이지에서 사설망의 MediaMTX로 요청할 수 있게 한다.
    "--disable-features=LocalNetworkAccessChecks,BlockInsecurePrivateNetworkRequests",
]
QOS_POLICY = "enshora-loadtest"
Row = dict[str, Any]
logger = logging.getLogger("live_stream")


def remote(host: str, command: str) -> None:
    # 원격 셸이 PowerShell이어도 $ 변수가 먼저 해석되지 않도록 인코딩해 보낸다.
    encoded = b64encode(command.encode("utf-16-le")).decode()
    subprocess.run(
        [*SSH, host, f"powershell -NoProfile -EncodedCommand {encoded}"],
        check=True, capture_output=True, timeout=40,
    )  # fmt: skip


def limit_upload(host: str, mbps: float | None) -> None:
    """송출 PC에서 Chrome의 업로드만 제한한다. None이면 제한을 푼다."""
    command = (
        f"Get-NetQosPolicy -PolicyStore ActiveStore | Where-Object Name -eq '{QOS_POLICY}' | "
        "Remove-NetQosPolicy -Confirm:$false"
    )
    if mbps is not None:
        command += (
            f"; New-NetQosPolicy -Name {QOS_POLICY} -PolicyStore ActiveStore "
            "-AppPathNameMatchCondition chrome.exe -NetworkProfile All "
            f"-ThrottleRateActionBitsPerSecond {int(mbps * 1_000_000)} -ErrorAction Stop"
        )
    remote(host, command)


@contextmanager
def sender_chrome(
    host: str, port: int, upload_mbps: float | None = None
) -> Iterator[None]:
    """송출 PC의 Chrome을 띄워 로컬 포트에 연결하고, 끝나면 제한까지 되돌린다."""
    tunnel = None
    try:
        limit_upload(host, upload_mbps)
        remote(host, "Start-ScheduledTask enshora-loadtest-sender")
        tunnel = subprocess.Popen(
            [*SSH, "-N", "-L", f"{port}:127.0.0.1:9222", host],
            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )  # fmt: skip
        yield
    finally:
        if tunnel is not None:
            tunnel.terminate()
        remote(
            host,
            "Stop-ScheduledTask enshora-loadtest-sender; "
            rf"powershell -ExecutionPolicy Bypass -File {REMOTE_DIR}\sender.ps1 -Stop",
        )
        limit_upload(host, None)


def write_csv(path: Path, rows: list[Row]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8-sig") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


async def read_metrics(host: str, seconds: int, rows: list[Row]) -> None:
    """송출 PC의 부하를 읽는다. PC 간 시계 차이를 피하려고 수신 시각을 기록한다."""
    process = await asyncio.create_subprocess_exec(
        *SSH, host,
        "powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass "
        rf"-File {REMOTE_DIR}\metrics.ps1 -Seconds {seconds} -Ip {host}",
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )  # fmt: skip
    assert process.stdout is not None
    try:
        async for line in process.stdout:
            values = line.decode("utf-8", "replace").strip().split(",")
            if len(values) == len(HOST_FIELDS) + 1 and values[0] != "time":
                numbers = map(float, values[1:])
                rows.append(
                    {"at": time.time(), **dict(zip(HOST_FIELDS, numbers, strict=True))}
                )
    finally:
        if process.returncode is None:
            process.terminate()
        await process.communicate()


async def collect(page: Page, name: str) -> list[Row]:
    stats = await page.evaluate("window.__liveStreamStats()")
    return [{"at": time.time(), "client": name, **stat} for stat in stats]


async def connect_sender(playwright: Any, port: int) -> Browser:
    for attempt in range(20):
        try:
            return await playwright.chromium.connect_over_cdp(
                f"http://127.0.0.1:{port}"
            )
        except Exception:
            if attempt == 19:
                raise
            await asyncio.sleep(1)
    raise RuntimeError("송출 Chrome에 연결하지 못했습니다.")


async def start_broadcast(browser: Browser, url: str) -> tuple[Page, str]:
    """송출을 시작하고 송출 화면과 서버가 발급한 시청 주소를 반환한다."""
    context = browser.contexts[0]
    await context.add_init_script(path=HERE / "inject.js")
    page = await context.new_page()
    await page.goto(f"{url}/studio", wait_until="domcontentloaded")
    await page.get_by_label("방송 제목").fill("부하테스트")
    await page.get_by_role("button", name="송출 시작").click()
    link = page.get_by_role("link", name="방송 시청 화면 열기")
    await link.wait_for(timeout=20_000)
    path = await link.get_attribute("href")
    return page, f"{url}{path}"


async def serve_media_page(context: BrowserContext, media_url: str) -> None:
    """MediaMTX와 같은 출처에서 테스트 페이지를 연다. 서버에는 파일을 두지 않는다."""
    await context.route(
        f"{media_url}/bench*",
        lambda route: route.fulfill(
            path=HERE / "mediamtx.html", content_type="text/html"
        ),
    )


async def start_media_broadcast(browser: Browser, media_url: str) -> tuple[Page, str]:
    context = browser.contexts[0]
    await context.add_init_script(path=HERE / "inject.js")
    await serve_media_page(context, media_url)
    page = await context.new_page()
    await page.goto(f"{media_url}/bench?role=publisher&path={MEDIA_PATH}")
    await page.get_by_text("connected", exact=True).wait_for(timeout=20_000)
    return page, f"{media_url}/bench?role=viewer&path={MEDIA_PATH}"


def read_server(host: str) -> Row:
    """미디어 서버의 누적 CPU 시간, 송수신량, MediaMTX 메모리를 읽는다."""
    command = (
        "head -1 /proc/stat; cat /sys/class/net/ens*/statistics/tx_bytes "
        "/sys/class/net/ens*/statistics/rx_bytes; ps -C mediamtx -o rss="
    )
    result = subprocess.run(
        [*SSH, host, command], check=True, capture_output=True, text=True, timeout=20
    )
    stat, sent, received, memory = result.stdout.strip().splitlines()
    ticks = [int(value) for value in stat.split()[1:9]]
    return {
        "at": time.time(),
        "busy": sum(ticks) - ticks[3] - ticks[4],
        "total": sum(ticks),
        "tx": int(sent),
        "rx": int(received),
        "mem_mb": round(int(memory) / 1024, 1),
    }


def summarize_server(first: Row | None, last: Row | None) -> Row:
    """측정 구간의 미디어 서버 부하. P2P에는 서버가 없으므로 비워 둔다."""
    keys = ("server_cpu_pct", "server_tx_mbps", "server_rx_mbps", "server_mem_mb")
    if first is None or last is None:
        return dict.fromkeys(keys)
    seconds = last["at"] - first["at"]
    cpu = 100 * (last["busy"] - first["busy"]) / max(1, last["total"] - first["total"])
    sent, received = (
        (last[key] - first[key]) * 8 / 1e6 / seconds for key in ("tx", "rx")
    )
    values = (round(cpu, 1), round(sent, 1), round(received, 1), last["mem_mb"])
    return dict(zip(keys, values, strict=True))


async def slow_down(page: Page, mbps: float, loss_pct: float) -> None:
    """이 시청자만 회선이 느린 상황을 만든다. 영상을 연결하기 전에 적용해야 한다."""
    # 화면의 이미지와 광고 영상이 제한된 회선을 나눠 쓰지 않게 한다.
    await page.route(
        "**/*",
        lambda route: (
            route.abort()
            if route.request.resource_type in ("image", "media", "font")
            else route.fallback()
        ),
    )
    session = await page.context.new_cdp_session(page)
    await session.send("Network.enable")
    await session.send(
        "Network.emulateNetworkConditions",
        {
            "offline": False,
            "latency": 0,
            "downloadThroughput": mbps * 1_000_000 / 8,
            "uploadThroughput": mbps * 1_000_000 / 8,
            "packetLoss": loss_pct,
            "packetQueueLength": 50,
        },
    )


async def open_viewer(
    browser: Browser,
    url: str,
    record_dir: Path | None = None,
    media_url: str | None = None,
    slow: tuple[float, float] | None = None,
) -> Page:
    """시청 화면을 연다. slow에는 (Mbps, 패킷 손실 %)를 준다."""
    size: Any = {"width": 1280, "height": 720}
    recording = (
        {"record_video_dir": record_dir, "record_video_size": size}
        if record_dir
        else {}
    )
    context = await browser.new_context(viewport=size, **recording)
    await context.add_init_script(path=HERE / "inject.js")
    if media_url:
        await serve_media_page(context, media_url)
    page = await context.new_page()
    if slow:
        await slow_down(page, *slow)
    await page.goto(url, wait_until="domcontentloaded")
    return page


def spans(samples: list[Row]) -> list[tuple[Row, Row, float]]:
    """연결별 첫 표본과 마지막 표본, 그 사이의 초를 반환한다."""
    groups: dict[tuple[str, int], list[Row]] = {}
    for sample in samples:
        groups.setdefault((sample["client"], sample["peer"]), []).append(sample)
    return [
        (rows[0], rows[-1], (rows[-1]["stats_ms"] - rows[0]["stats_ms"]) / 1000)
        for rows in groups.values()
        if rows[-1]["stats_ms"] > rows[0]["stats_ms"]
    ]


def summarize_slow(samples: list[Row], viewers: int) -> Row:
    """느린 첫 시청자와 나머지 시청자의 품질을 나눠 집계한다."""
    keys = (
        "good_viewers",
        "view_fps_median",
        "view_mbps_median",
        "view_height_median",
        "view_720p_pct_median",
        "freeze_pct_max",
        "loss_pct",
    )
    groups = {
        "slow": ([row for row in samples if row["client"] == "viewer01"], 1),
        "others": (
            [row for row in samples if row["client"] not in ("viewer01", "sender")],
            viewers - 1,
        ),
    }
    result: Row = {}
    for name, (rows, count) in groups.items():
        summary = summarize(rows, [], [0], count)
        result |= {f"{name}_{key}": summary[key] for key in keys}
    return result


def delta(first: Row, last: Row, key: str) -> float:
    return (last[key] or 0) - (first[key] or 0)


def summarize(
    samples: list[Row], host: list[Row], viewer_cpu: list[float], viewers: int
) -> Row:
    incoming = spans([row for row in samples if row["direction"] == "in"])
    outgoing = spans([row for row in samples if row["direction"] == "out"])
    fps = [delta(a, b, "frames") / s for a, b, s in incoming]
    freeze = [100 * delta(a, b, "freeze_s") / s for a, b, s in incoming]
    lost = sum(delta(a, b, "lost") for a, b, _ in incoming)
    received = sum(delta(a, b, "packets") for a, b, _ in incoming)
    # 회선이 부족하면 FPS 대신 해상도가 낮아지므로 720p를 유지한 비율도 본다.
    heights: dict[tuple[str, int], list[bool]] = {}
    for row in samples:
        if row["direction"] == "in":
            key = (row["client"], row["peer"])
            heights.setdefault(key, []).append((row["height"] or 0) >= 720)
    hd_share = [
        100 * statistics.fmean(heights[(a["client"], a["peer"])])
        for a, _, _ in incoming
    ]
    good = sum(
        f >= 24 and z < 1 and h >= 95
        for f, z, h in zip(fps, freeze, hd_share, strict=True)
    )

    def middle(values: list[float]) -> float | None:
        return round(statistics.median(values), 2) if values else None

    def average(key: str) -> float | None:
        return round(statistics.fmean(row[key] for row in host), 1) if host else None

    return {
        "viewers": viewers,
        "receiving": sum(value > 0 for value in fps),
        "sender_peers": len(outgoing),
        "good_viewers": good,
        "is_pass": good >= 0.95 * viewers and len(incoming) == viewers,
        "sender_cpu_pct": average("cpu_pct"),
        "sender_chrome_cpu_pct": average("chrome_cpu_pct"),
        "sender_mem_mb": average("mem_used_mb"),
        "sender_nic_tx_mbps": average("tx_mbps"),
        "sender_video_mbps": round(
            sum(delta(a, b, "bytes") * 8 / 1e6 / s for a, b, s in outgoing), 2
        ),
        "encode_fps": middle([delta(a, b, "frames") / s for a, b, s in outgoing]),
        "limited_cpu_pct": middle(
            [100 * delta(a, b, "limit_cpu_s") / s for a, b, s in outgoing]
        ),
        "limited_bandwidth_pct": middle(
            [100 * delta(a, b, "limit_bandwidth_s") / s for a, b, s in outgoing]
        ),
        "view_fps_median": middle(fps),
        "view_fps_min": round(min(fps), 2) if fps else None,
        "view_height_median": middle([b["height"] or 0 for _, b, _ in incoming]),
        "view_720p_pct_median": middle(hd_share),
        "view_mbps_median": middle(
            [delta(a, b, "bytes") * 8 / 1e6 / s for a, b, s in incoming]
        ),
        "freeze_pct_max": round(max(freeze), 2) if freeze else None,
        "loss_pct": round(100 * lost / max(1, lost + received), 3),
        "join_ms_median": middle(
            [b["join_ms"] for _, b, _ in incoming if b["join_ms"] is not None]
        ),
        "viewer_pc_cpu_pct": round(statistics.fmean(viewer_cpu), 1),
        "codec": ",".join(sorted({str(b["codec"]) for _, b, _ in outgoing})),
        "encoder": ",".join(sorted({str(b["encoder"]) for _, b, _ in outgoing})),
    }


async def measure(options: argparse.Namespace, output: Path) -> list[Row]:
    summaries: list[Row] = []
    samples: list[Row] = []
    host_rows: list[Row] = []
    stage_seconds = options.settle + options.seconds + 20
    total = options.rounds * (len(options.stages) * stage_seconds + 30) + 60
    media_url = options.media_url if options.mode == "mediamtx" else None
    metrics = asyncio.create_task(read_metrics(options.sender, total, host_rows))
    try:
        async with async_playwright() as playwright:
            sender = await connect_sender(playwright, options.port)
            for round_number in range(1, options.rounds + 1):
                viewers_browser = await playwright.chromium.launch(
                    channel="chrome", args=VIEWER_ARGS
                )
                publisher, watch_url = (
                    await start_media_broadcast(sender, media_url)
                    if media_url
                    else await start_broadcast(sender, options.url)
                )
                pages: list[Page] = []
                try:
                    for viewers in options.stages:
                        while len(pages) < viewers:
                            record_dir = (
                                output if options.record and not pages else None
                            )
                            slow = (
                                (options.slow_mbps, options.slow_loss)
                                if options.slow_mbps and not pages
                                else None
                            )
                            pages.append(
                                await open_viewer(
                                    viewers_browser,
                                    watch_url,
                                    record_dir,
                                    media_url,
                                    slow,
                                )
                            )
                        await asyncio.sleep(options.settle)
                        stage: list[Row] = []
                        viewer_cpu: list[float] = []
                        server_first = server_last = None
                        if media_url:
                            server_first = await asyncio.to_thread(
                                read_server, options.media_ssh
                            )
                        psutil.cpu_percent()
                        started = time.time()
                        clients = [
                            (publisher, "sender"),
                            *(
                                (page, f"viewer{i:02}")
                                for i, page in enumerate(pages, 1)
                            ),
                        ]
                        for second in range(options.seconds + 1):
                            await asyncio.sleep(max(0, started + second - time.time()))
                            for rows in await asyncio.gather(
                                *(collect(page, name) for page, name in clients)
                            ):
                                stage.extend(rows)
                            if second:
                                viewer_cpu.append(psutil.cpu_percent())
                        ended = time.time()
                        if media_url:
                            server_last = await asyncio.to_thread(
                                read_server, options.media_ssh
                            )
                        load = [
                            row for row in host_rows if started < row["at"] <= ended
                        ]
                        summary = {
                            "mode": options.mode,
                            "scenario": options.scenario,
                            "upload_limit_mbps": options.upload_mbps,
                            "round": round_number,
                            **summarize(stage, load, viewer_cpu, viewers),
                            **summarize_server(server_first, server_last),
                            **(
                                summarize_slow(stage, viewers)
                                if options.slow_mbps
                                else {}
                            ),
                        }
                        summaries.append(summary)
                        samples.extend(
                            {"round": round_number, "viewers": viewers, **row}
                            for row in stage
                        )
                        logger.info("%s", summary)
                        if summary["sender_peers"] != (1 if media_url else viewers):
                            # 메인 화면의 미리보기도 송출 PC에 직접 연결된다.
                            logger.warning("테스트 시청자 외의 연결이 섞였습니다.")
                        if viewers in options.capture and round_number == 1:
                            capture(options.sender, output, viewers)
                        if summary["view_fps_median"] is None or (
                            summary["view_fps_median"] < options.stop_fps
                        ):
                            logger.warning("화면이 심하게 끊겨 이 회차를 마칩니다.")
                            break
                finally:
                    if options.record and pages:
                        await pages[0].context.close()
                    await viewers_browser.close()
                    await publisher.close()
                    write_csv(output / "summary.csv", summaries)
                    write_csv(output / "samples.csv", samples)
                    write_csv(output / "sender_host.csv", host_rows)
                await asyncio.sleep(5)
    finally:
        metrics.cancel()
        await asyncio.gather(metrics, return_exceptions=True)
    return summaries


def capture(host: str, output: Path, viewers: int) -> None:
    """측정 직후의 작업 관리자 화면을 저장한다. 실패해도 측정은 계속한다."""
    try:
        remote(
            host,
            rf"Remove-Item {REMOTE_DIR}\capture.log -ErrorAction SilentlyContinue; "
            "Start-ScheduledTask enshora-loadtest-capture; "
            rf"foreach($i in 1..20){{Start-Sleep 1; if(Test-Path {REMOTE_DIR}\capture.log)"
            "{break}}",
        )
        subprocess.run(
            ["scp", "-q", "-o", "BatchMode=yes",
             f"{host}:C:/enshora-loadtest/capture.png",
             str(output / f"taskmgr-viewers{viewers:02}.png")],
            check=True, capture_output=True, timeout=40,
        )  # fmt: skip
    except (subprocess.SubprocessError, OSError) as error:
        logger.warning("화면 캡처에 실패했습니다: %s", error)


def parse_options() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("p2p", "mediamtx"), default="p2p")
    parser.add_argument("--scenario", default="s1", help="결과에 남길 시나리오 이름")
    parser.add_argument("--url", default="https://enshora.kro.kr")
    parser.add_argument("--media-url", default="http://192.168.0.190:8889")
    parser.add_argument("--media-ssh", default="ubuntu@192.168.0.190")
    parser.add_argument("--sender", default="192.168.0.163", help="송출 PC의 SSH 주소")
    parser.add_argument("--port", type=int, default=9222)
    parser.add_argument("--stages", type=int, nargs="+", default=[1, 3, 5, 8, 10])
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--settle", type=int, default=30, help="안정화 시간(초)")
    parser.add_argument("--seconds", type=int, default=60, help="측정 시간(초)")
    parser.add_argument("--upload-mbps", type=float, help="송출 Chrome의 업로드 제한")
    parser.add_argument(
        "--record", action="store_true", help="첫 시청 화면 녹화(시연용)"
    )
    parser.add_argument("--slow-mbps", type=float, help="첫 시청자의 회선 속도 제한")
    parser.add_argument("--slow-loss", type=float, default=3, help="패킷 손실(%%)")
    parser.add_argument("--stop-fps", type=float, default=10)
    parser.add_argument(
        "--capture", type=int, nargs="*", default=[], help="캡처할 인원"
    )
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    options = parse_options()
    options.stages = sorted(set(options.stages))
    output = HERE / "results" / f"{datetime.now():%Y%m%d-%H%M%S}-{options.scenario}"
    output.mkdir(parents=True)
    with sender_chrome(options.sender, options.port, options.upload_mbps):
        asyncio.run(measure(options, output))
    logger.info("결과: %s", output)


if __name__ == "__main__":
    main()
