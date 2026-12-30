"""익명 시청자와 인증된 송신자 한 명으로 라이브 채팅 전달 시간을 측정한다."""

import argparse
import asyncio
import csv
import json
import os
from math import ceil
from pathlib import Path
from time import perf_counter
from urllib.parse import quote
from uuid import uuid4

import httpx

try:
    from websockets.asyncio.client import ClientConnection, connect
    from websockets.exceptions import WebSocketException
except ImportError:
    raise SystemExit(
        "python -m pip install 'websockets>=14' 로 설치해 주세요."
    ) from None


async def join(url: str, token: str | None = None) -> ClientConnection | None:
    socket = None
    try:
        socket = await connect(url, open_timeout=10, close_timeout=2)
        await socket.send(json.dumps({"access_token": token} if token else {}))
        ready = json.loads(await asyncio.wait_for(socket.recv(), 10))
        if ready["type"] != "ready" or ready["can_send"] is not (token is not None):
            raise ValueError("채팅 참여 권한을 확인하세요.")
        return socket
    except (OSError, WebSocketException, ValueError, KeyError, TypeError) as exc:
        print(f"연결 실패: {exc}")
        if socket is not None:
            await socket.close()
        return None


async def burst(url: str, token: str, count: int) -> int:
    async with httpx.AsyncClient(timeout=10) as client:

        async def like() -> bool:
            try:
                response = await client.post(
                    url, headers={"Authorization": f"Bearer {token}"}
                )
                return (
                    response.status_code == 200
                    and type(response.json()["like_count"]) is int
                )
            except (httpx.HTTPError, KeyError, TypeError, ValueError):
                return False

        return sum(await asyncio.gather(*(like() for _ in range(count))))


async def benchmark(args: argparse.Namespace, token: str) -> int:
    key = quote(args.route_key, safe="")
    base = f"{args.live_url.rstrip('/')}/api/live/broadcasts/{key}"
    url = base.replace("http", "ws", 1) + "/chat"
    sender, *connections = await asyncio.gather(
        join(url, token), *(join(url) for _ in range(args.viewers))
    )
    viewers = [socket for socket in connections if socket is not None]
    print(
        f"연결 성공: 시청자 {len(viewers)}/{args.viewers}, 송신자 {int(sender is not None)}/1"
    )
    if sender is None or not viewers:
        await asyncio.gather(*(s.close() for s in [sender, *viewers] if s is not None))
        return 1

    prefix = uuid4().hex
    sent: dict[str, float] = {}
    samples: list[tuple[int, str, float]] = []

    async def receive(socket: ClientConnection, index: int) -> None:
        seen: set[str] = set()
        try:
            async for raw in socket:
                event = json.loads(raw)
                body = event.get("body")
                if event.get("type") != "message" or body not in sent or body in seen:
                    continue
                seen.add(body)
                # 송신자에게 돌아오는 메시지는 읽되 시청자 통계에서는 제외한다.
                if index:
                    samples.append((index, body, (perf_counter() - sent[body]) * 1000))
                if len(seen) == args.messages:
                    return
        except (WebSocketException, ValueError, AttributeError, TypeError) as exc:
            print(f"수신 중단 ({index}): {exc}")

    readers = [
        asyncio.create_task(receive(socket, index))
        for index, socket in enumerate([sender, *viewers])
    ]
    likes = (
        asyncio.create_task(burst(base + "/likes", token, args.likes))
        if args.likes
        else None
    )
    start = perf_counter()
    try:
        for number in range(args.messages):
            if number:
                await asyncio.sleep(args.interval)
            body = f"{prefix}-{number}"
            sent[body] = perf_counter()
            await sender.send(json.dumps({"body": body}))
        await asyncio.wait(readers[1:], timeout=args.timeout)
    except (WebSocketException, OSError) as exc:
        print(f"송신 중단: {exc}")
    finally:
        duration = perf_counter() - start
        for reader in readers:
            reader.cancel()
        await asyncio.gather(*readers, return_exceptions=True)
        await asyncio.gather(*(s.close() for s in [sender, *viewers]))

    successes = await likes if likes else 0
    if likes:
        print(f"좋아요 성공: {successes}/{args.likes}")
    expected = args.viewers * args.messages
    print(
        f"시청자 수신: {len(samples)}/{expected}, {len(samples) / duration:.2f} msg/s"
    )
    if samples:
        times = sorted(row[2] for row in samples)
        for percentile in (50, 95, 99):
            value = times[ceil(len(times) * percentile / 100) - 1]
            print(f"P{percentile}: {value:.2f} ms")
    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["viewer", "body", "latency_ms"])
            writer.writerows(samples)
    return 0 if len(samples) == expected and successes == args.likes else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-url", required=True, help="http(s)://호스트:포트")
    parser.add_argument("--route-key", required=True, help="현재 라이브 방송 키")
    parser.add_argument("--viewers", type=int, default=50)
    parser.add_argument("--messages", type=int, default=20)
    parser.add_argument("--interval", type=float, default=0.1, help="송신 간격(초)")
    parser.add_argument(
        "--timeout", type=float, default=10, help="마지막 송신 후 대기 시간(초)"
    )
    parser.add_argument("--likes", type=int, default=0)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    token = os.getenv("ENSHORA_USER_TOKEN")
    if not token:
        parser.error("ENSHORA_USER_TOKEN 환경변수가 필요합니다.")
    if (
        min(args.viewers, args.messages) < 1
        or args.likes < 0
        or args.interval < 0
        or args.timeout <= 0
    ):
        parser.error(
            "시청자, 메시지, 대기 시간은 양수이고 좋아요와 간격은 0 이상이어야 합니다."
        )
    return asyncio.run(benchmark(args, token))


if __name__ == "__main__":
    raise SystemExit(main())
