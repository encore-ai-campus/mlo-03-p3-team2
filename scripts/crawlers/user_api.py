import json
import logging
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from itertools import islice
from time import sleep
from typing import Any

import httpx
from pydantic import HttpUrl

from .config import CrawlerError, Settings
from .storage import Product

LOGGER = logging.getLogger(__name__)
BATCH_SIZE = 1000
ATTEMPTS = 3


def open_api(url: HttpUrl | None) -> httpx.Client:
    if (
        url is None
        or url.scheme != "https"
        or url.username is not None
        or url.password is not None
        or url.query is not None
        or url.fragment is not None
    ):
        raise CrawlerError("크롤러 내부 HTTPS API 주소를 확인해 주세요.")
    return httpx.Client(base_url=str(url), timeout=httpx.Timeout(30, connect=5))


def request(client: httpx.Client, method: str, path: str, **kwargs: Any) -> Any:
    for attempt in range(ATTEMPTS):
        try:
            response = client.request(method, path, **kwargs)
        except httpx.TransportError:
            failure = "연결 오류 또는 시간 초과"
        else:
            if response.status_code == 200:
                try:
                    return response.json()
                except ValueError as exc:
                    raise CrawlerError(f"{path}: API 응답을 확인해 주세요.") from exc
            failure = f"HTTP {response.status_code}"
            if response.status_code != 429 and not response.is_server_error:
                break
        if attempt + 1 < ATTEMPTS:
            sleep(2**attempt)
    raise CrawlerError(f"{path}: {failure}")


def broadcast(client: httpx.Client, key: str | int) -> dict:
    selector = "broadcast_id" if isinstance(key, int) else "broadcast_key"
    return request(
        client, "GET", "/api/internal/crawler-broadcasts", params={selector: key}
    )


def stored_products(
    user: httpx.Client, live: httpx.Client, source: str, key: str | int
) -> tuple[int, dict[str, str | None]]:
    info = broadcast(live, key)
    broadcast_id = info["broadcast_id"]
    linked = set(info["product_ids"])
    rows = request(
        user,
        "GET",
        "/api/internal/crawler-products",
        params={"source": source, "broadcast_id": broadcast_id},
    )
    return broadcast_id, {
        row["source_id"]: row["image_url"]
        if row["image_url"] != info["thumbnail_url"]
        else None
        for row in rows
        if row["product_id"] in linked
    }


def existing_ids(
    settings: Settings, source: str, category_keys: Mapping[str, str | int]
) -> dict[str, set[str]]:
    with (
        open_api(settings.user_api_base_url) as user,
        open_api(settings.live_api_base_url) as live,
    ):
        return {
            code: set(stored_products(user, live, source, key)[1])
            for code, key in category_keys.items()
        }


def open_journal(settings: Settings) -> sqlite3.Connection:
    settings.crawler_journal_path.parent.mkdir(parents=True, exist_ok=True)
    journal = sqlite3.connect(settings.crawler_journal_path)
    journal.execute("""
        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            payload TEXT NOT NULL,
            links TEXT
        )
    """)
    return journal


def finish_batches(
    journal: sqlite3.Connection, user: httpx.Client, live: httpx.Client, source: str
) -> int:
    count = 0
    rows = journal.execute(
        "SELECT id, payload, links FROM batches WHERE source = ? ORDER BY id", (source,)
    ).fetchall()
    for batch_id, payload_json, links_json in rows:
        payload = json.loads(payload_json)
        step = "방송 연결"
        try:
            if links_json is None:
                step = "상품 저장"
                # 전환 전에 저장된 미완료 배치도 새 API로 재시도한다.
                payload.pop("channel_id", None)
                saved = request(
                    user, "POST", "/api/internal/crawler-product-batches", json=payload
                )
                product_ids = [item["product_id"] for item in saved["items"]]
                if (
                    saved["broadcast_id"] != payload["broadcast_id"]
                    or [item["source_id"] for item in saved["items"]]
                    != [item["source_id"] for item in payload["items"]]
                    or len(set(product_ids)) != len(product_ids)
                ):
                    raise CrawlerError("상품 저장 응답이 요청과 일치하지 않습니다.")
                links_json = json.dumps(product_ids)
                with journal:
                    journal.execute(
                        "UPDATE batches SET links = ? WHERE id = ?",
                        (links_json, batch_id),
                    )
            step = "방송 연결"
            product_ids = json.loads(links_json)
            links = request(
                live,
                "POST",
                "/api/internal/crawler-broadcast-products",
                json={
                    "broadcast_id": payload["broadcast_id"],
                    "product_ids": product_ids,
                },
            )
            if [link["product_id"] for link in links] != product_ids:
                raise CrawlerError("방송 연결 응답이 요청과 일치하지 않습니다.")
        except (CrawlerError, KeyError, TypeError) as exc:
            raise CrawlerError(
                f"{source} 방송 {payload['broadcast_id']} 배치 {batch_id} {step} 실패 "
                f"(완료 {count}건, {exc})"
            ) from exc
        with journal:
            journal.execute("DELETE FROM batches WHERE id = ?", (batch_id,))
        count += len(product_ids)
    return count


def resume_product_batches(settings: Settings, source: str) -> int:
    if not settings.crawler_journal_path.exists():
        return 0
    with (
        closing(open_journal(settings)) as journal,
        open_api(settings.user_api_base_url) as user,
        open_api(settings.live_api_base_url) as live,
    ):
        return finish_batches(journal, user, live, source)


def save_product_batches(
    settings: Settings,
    source: str,
    products: dict[str, list[Product]],
    category_keys: Mapping[str, str | int],
) -> int:
    if not any(products.values()):
        return 0
    with (
        closing(open_journal(settings)) as journal,
        open_api(settings.user_api_base_url) as user,
        open_api(settings.live_api_base_url) as live,
    ):
        broadcasts = {
            code: broadcast(live, category_keys[code])
            for code, items in products.items()
            if items
        }
        with journal:
            for code, info in broadcasts.items():
                rows = iter(products[code])
                while batch := list(islice(rows, BATCH_SIZE)):
                    payload = {
                        "source": source,
                        "broadcast_id": info["broadcast_id"],
                        "thumbnail_url": info["thumbnail_url"],
                        "items": [
                            {
                                "source_id": item.source_id,
                                "name": item.name,
                                "list_price": item.price,
                                "image_url": item.image_url,
                            }
                            for item in batch
                        ],
                    }
                    journal.execute(
                        "INSERT INTO batches (source, payload) VALUES (?, ?)",
                        (source, json.dumps(payload, ensure_ascii=False)),
                    )
        return finish_batches(journal, user, live, source)
