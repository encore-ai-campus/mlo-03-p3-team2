import json
import sys
from contextlib import closing
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import httpx
import pytest
from pydantic import HttpUrl, SecretStr

from scripts.crawlers import import_cjthemarket, import_kurly, import_oasis, user_api
from scripts.crawlers.config import CrawlerError, Settings
from scripts.crawlers.storage import Product


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        user_api_base_url=HttpUrl("https://user.test"),
        live_api_base_url=HttpUrl("https://live.test"),
        crawler_journal_path=tmp_path / "pending.sqlite3",
    )


@pytest.fixture
def requests(monkeypatch: pytest.MonkeyPatch) -> list:
    calls = []
    state = {"live_failure": False, "lose_reply": False}

    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = json.loads(request.content) if request.content else None
        calls.append((request.url.host, path, body))
        if path.endswith("/crawler-broadcasts"):
            return httpx.Response(
                200,
                json={
                    "broadcast_id": 17,
                    "thumbnail_url": None,
                    "product_ids": [],
                },
            )
        if path.endswith("/crawler-products"):
            return httpx.Response(200, json=[])
        if path.endswith("/crawler-product-batches"):
            if state["lose_reply"]:
                state["lose_reply"] = False
                raise httpx.ReadTimeout("상품 저장 응답 유실")
            return httpx.Response(
                200,
                json={
                    "broadcast_id": 17,
                    "items": [
                        {"source_id": item["source_id"], "product_id": index}
                        for index, item in enumerate(body["items"], 101)
                    ],
                },
            )
        assert path.endswith("/crawler-broadcast-products")
        if state["live_failure"]:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json=[
                {"product_id": product_id, "display_order": index}
                for index, product_id in enumerate(body["product_ids"], 1)
            ],
        )

    def open_api(url: HttpUrl) -> httpx.Client:
        return httpx.Client(base_url=str(url), transport=httpx.MockTransport(handle))

    monkeypatch.setattr(user_api, "open_api", open_api)
    monkeypatch.setattr(user_api, "sleep", Mock())
    return calls, state


@pytest.mark.parametrize(
    ("crawler", "category", "source"),
    [
        (import_kurly, "907", "kurly"),
        (import_cjthemarket, "0036", "cjthemarket"),
        (import_oasis, "53", "oasis"),
    ],
)
def test_normal_cli_uses_user_and_live(
    monkeypatch: pytest.MonkeyPatch,
    crawler: ModuleType,
    category: str,
    source: str,
    settings: Settings,
    requests: tuple,
) -> None:
    calls, _ = requests
    monkeypatch.setattr(crawler, "load_settings", lambda: settings)
    monkeypatch.setattr(
        crawler, "Database", Mock(side_effect=AssertionError("DB 접근"))
    )
    monkeypatch.setattr(
        crawler,
        "collect_products",
        Mock(return_value={category: [Product("123", "상품", 3000)]}),
    )
    monkeypatch.setattr(sys, "argv", ["crawler", "--category", category])
    assert crawler.main() == 0
    assert calls[-2:] == [
        (
            "user.test",
            "/api/internal/crawler-product-batches",
            {
                "broadcast_id": 17,
                "thumbnail_url": None,
                "source": source,
                "items": [
                    {
                        "source_id": "123",
                        "name": "상품",
                        "list_price": 3000,
                        "image_url": None,
                    }
                ],
            },
        ),
        (
            "live.test",
            "/api/internal/crawler-broadcast-products",
            {"broadcast_id": 17, "product_ids": [101]},
        ),
    ]


def test_resume_after_link_failure_without_resaving_product(
    settings: Settings,
    requests: tuple,
) -> None:
    calls, state = requests
    state["live_failure"] = True
    with pytest.raises(CrawlerError, match="방송 연결 실패"):
        user_api.save_product_batches(
            settings, "kurly", {"907": [Product("123", "상품", 3000)]}, {"907": "101"}
        )
    assert (
        len([call for call in calls if call[1].endswith("crawler-broadcast-products")])
        == 3
    )
    assert (
        len([call for call in calls if call[1].endswith("crawler-product-batches")])
        == 1
    )
    calls.clear()
    state["live_failure"] = False
    assert user_api.resume_product_batches(settings, "kurly") == 1
    assert calls == [
        (
            "live.test",
            "/api/internal/crawler-broadcast-products",
            {"broadcast_id": 17, "product_ids": [101]},
        )
    ]
    assert user_api.resume_product_batches(settings, "kurly") == 0


def test_lost_product_response_retries_identical_batch(
    settings: Settings,
    requests: tuple,
) -> None:
    calls, state = requests
    state["lose_reply"] = True
    assert (
        user_api.save_product_batches(
            settings, "kurly", {"907": [Product("123", "상품", 3000)]}, {"907": "101"}
        )
        == 1
    )
    attempts = [call for call in calls if call[1].endswith("crawler-product-batches")]
    assert len(attempts) == 2
    assert attempts[0] == attempts[1]


def test_pending_batch_from_before_channel_removal(
    settings: Settings, requests: tuple
) -> None:
    calls, _ = requests
    payload = {
        "source": "kurly",
        "broadcast_id": 17,
        "channel_id": 1,
        "items": [{"source_id": "123", "name": "상품", "list_price": 3000}],
    }
    with closing(user_api.open_journal(settings)) as journal, journal:
        journal.execute(
            "INSERT INTO batches (source, payload) VALUES (?, ?)",
            ("kurly", json.dumps(payload)),
        )

    assert user_api.resume_product_batches(settings, "kurly") == 1
    payload.pop("channel_id")
    assert calls == [
        ("user.test", "/api/internal/crawler-product-batches", payload),
        (
            "live.test",
            "/api/internal/crawler-broadcast-products",
            {"broadcast_id": 17, "product_ids": [101]},
        ),
    ]
    assert user_api.resume_product_batches(settings, "kurly") == 0


def test_copies_require_separate_test_database() -> None:
    with pytest.raises(CrawlerError, match="CRAWLER_TEST_DB_URL"):
        Settings(_env_file=None).for_test_copies()
    with pytest.raises(CrawlerError, match="_test"):
        Settings(
            _env_file=None, crawler_test_db_url=SecretStr("mysql://localhost/enshora")
        ).for_test_copies()
    settings = Settings(_env_file=None, crawler_test_db_url=SecretStr("sqlite://"))
    assert settings.for_test_copies().get_database_url().get_backend_name() == "sqlite"
