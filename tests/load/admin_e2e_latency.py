"""다른 좋아요 요청이 없는 환경에서 관리자 집계 지연을 측정한다."""

import argparse
import csv
import os
from pathlib import Path
from time import perf_counter, sleep
from urllib.parse import quote

import httpx

TARGET_SECONDS = 5.0


def like_count(client: httpx.Client, url: str, token: str) -> int:
    response = client.get(url, headers={"Authorization": f"Bearer {token}"})
    response.raise_for_status()
    count = response.json()["like_count"]
    if type(count) is not int:
        raise ValueError("관리자 like_count 형식 오류")
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-url", required=True, help="Live 서버 기본 URL")
    parser.add_argument("--admin-url", required=True, help="Admin 서버 기본 URL")
    parser.add_argument("--route-key", required=True)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--poll-interval", type=float, default=0.1, help="초 단위")
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    user = os.getenv("ENSHORA_USER_TOKEN")
    admin = os.getenv("ENSHORA_ADMIN_TOKEN")
    if not user or not admin:
        parser.error("ENSHORA_USER_TOKEN, ENSHORA_ADMIN_TOKEN 환경변수가 필요합니다.")
    if args.rounds < 1 or not 0 < args.poll_interval <= TARGET_SECONDS:
        parser.error("rounds는 1 이상, poll-interval은 0초 초과 5초 이하입니다.")

    key = quote(args.route_key, safe="")
    likes = f"{args.live_url.rstrip('/')}/api/live/broadcasts/{key}/likes"
    dashboard = f"{args.admin_url.rstrip('/')}/api/admin/dashboard"
    rows = []
    with httpx.Client(timeout=10) as client:
        for number in range(1, args.rounds + 1):
            before = after = None
            result = "timeout"
            elapsed = None
            try:
                before = like_count(client, dashboard, admin)
                start = perf_counter()
                response = client.post(
                    likes, headers={"Authorization": f"Bearer {user}"}
                )
                response.raise_for_status()
                if type(response.json()["like_count"]) is not int:
                    raise ValueError("Live like_count 형식 오류")
                while True:
                    after = like_count(client, dashboard, admin)
                    duration = perf_counter() - start
                    if after > before:
                        elapsed = round(duration, 6)
                        result = "pass" if duration <= TARGET_SECONDS else "late"
                        if after != before + 1:
                            result = "ambiguous"
                        break
                    if duration >= TARGET_SECONDS:
                        break
                    sleep(min(args.poll_interval, TARGET_SECONDS - duration))
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
                result = f"error: {exc}"
            print(f"{number}: {result}, {elapsed} s ({before} -> {after})")
            rows.append((number, before, after, elapsed, result))
            # 미반영 이벤트를 다음 회차의 성공으로 오인하지 않는다.
            if result not in ("pass", "late"):
                break

    if args.csv:
        with args.csv.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["round", "before", "after", "latency_s", "result"])
            writer.writerows(rows)
    passed = sum(row[-1] == "pass" for row in rows)
    print(f"5.0초 이내: {passed}/{len(rows)} (계획 {args.rounds}회)")
    return 0 if passed == args.rounds else 1


if __name__ == "__main__":
    raise SystemExit(main())
