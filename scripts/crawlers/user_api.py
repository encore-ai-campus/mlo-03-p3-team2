import json
import logging
import sqlite3
from contextlib import closing
from time import sleep
from typing import Any

import httpx
from pydantic import HttpUrl

from .categories import category_options
from .config import CrawlerError, Settings, load_settings
from .db import Database
from .media import open_image_client, open_storage, upload_image
from .storage import Product, classified, save_copies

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


def stored_products(client: httpx.Client, source: str) -> list[dict]:
    return request(
        client, "GET", "/api/internal/crawler-products", params={"source": source}
    )


def existing_ids(
    settings: Settings, source: str, categories: list[str]
) -> dict[str, set[str]]:
    with open_api(settings.user_api_base_url) as user:
        rows = stored_products(user, source)
    options_by_code = {code: category_options(source, code) for code in categories}
    return {
        code: {row["source_id"] for row in rows if row["category_code"] in options}
        for code, options in options_by_code.items()
    }


def open_journal(settings: Settings) -> sqlite3.Connection:
    settings.crawler_journal_path.parent.mkdir(parents=True, exist_ok=True)
    journal = sqlite3.connect(settings.crawler_journal_path)
    journal.executescript("""
        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            payload TEXT NOT NULL,
            links TEXT
        );
        CREATE TABLE IF NOT EXISTS catalog_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            payload TEXT NOT NULL
        );
    """)
    return journal


def finish_batches(journal: sqlite3.Connection, user: httpx.Client, source: str) -> int:
    legacy = journal.execute(
        "SELECT id FROM batches WHERE source = ? ORDER BY id LIMIT 1", (source,)
    ).fetchone()
    if legacy:
        raise CrawlerError(
            f"{source} 이전 방송 배치 {legacy[0]}를 구버전에서 먼저 처리해 주세요."
        )
    count = 0
    rows = journal.execute(
        "SELECT id, payload FROM catalog_batches WHERE source = ? ORDER BY id",
        (source,),
    ).fetchall()
    for batch_id, payload_json in rows:
        payload = json.loads(payload_json)
        saved = request(
            user, "POST", "/api/internal/crawler-product-batches", json=payload
        )
        if [row["source_id"] for row in saved["items"]] != [
            row["source_id"] for row in payload["items"]
        ]:
            raise CrawlerError(
                f"{source} 배치 {batch_id} 저장 응답이 요청과 일치하지 않습니다."
            )
        with journal:
            journal.execute("DELETE FROM catalog_batches WHERE id = ?", (batch_id,))
        count += len(saved["items"])
    return count


def resume_product_batches(settings: Settings, source: str) -> int:
    if not settings.crawler_journal_path.exists():
        return 0
    with (
        closing(open_journal(settings)) as journal,
        open_api(settings.user_api_base_url) as user,
    ):
        return finish_batches(journal, user, source)


def save_product_batches(
    settings: Settings, source: str, products: list[tuple[str, Product]]
) -> int:
    if not products:
        return 0
    storage = open_storage(settings)
    with (
        closing(open_journal(settings)) as journal,
        open_api(settings.user_api_base_url) as user,
        open_image_client() as images,
    ):
        count = finish_batches(journal, user, source)
        pending = []
        for code, product in products:
            path = upload_image(
                images, storage, source, product.source_id, product.image_url or ""
            )
            if not path:
                LOGGER.info(
                    "%s 상품 %s 이미지 없음 또는 형식 오류", source, product.source_id
                )
                continue
            pending.append(
                {
                    "source_id": product.source_id,
                    "name": product.name,
                    "list_price": product.price,
                    "category_code": code,
                    "image_url": path,
                }
            )
            if len(pending) == BATCH_SIZE:
                count += submit_batch(journal, user, source, pending)
                pending = []
        if pending:
            count += submit_batch(journal, user, source, pending)
    return count


def submit_batch(
    journal: sqlite3.Connection, user: httpx.Client, source: str, items: list[dict]
) -> int:
    with journal:
        journal.execute(
            "INSERT INTO catalog_batches (source, payload) VALUES (?, ?)",
            (
                source,
                json.dumps({"source": source, "items": items}, ensure_ascii=False),
            ),
        )
    return finish_batches(journal, user, source)


def import_products(
    source: str,
    products: dict[str, list[Product]],
    *,
    dry_run: bool,
    copies: int | None,
    settings: Settings | None = None,
) -> int:
    items = classified(source, products)
    if dry_run:
        for code, product in items[:5]:
            LOGGER.info("%s | %s | %s원", code, product.name, product.price)
        LOGGER.info(
            "분류 %s개, 제외 또는 중복 %s개, 적재 예정 %s개",
            len(items),
            sum(map(len, products.values())) - len(items),
            len(items) * (copies or 1),
        )
        return 0
    settings = settings or load_settings()
    if copies is None:
        return save_product_batches(settings, source, items)
    database = Database(settings.for_test_copies())
    try:
        with database.connect() as conn, conn.begin():
            return save_copies(conn, items, copies)
    finally:
        database.dispose()
