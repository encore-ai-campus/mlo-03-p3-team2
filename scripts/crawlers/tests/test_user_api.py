import json
import sys
from contextlib import closing
from types import ModuleType
from unittest.mock import Mock

import httpx
import pytest

from scripts.crawlers import import_cjthemarket, import_kurly, import_oasis, user_api
from scripts.crawlers.config import CrawlerError, Settings
from scripts.crawlers.storage import Product

IMAGE = "https://images.test/p.jpg"
UPLOADED = "/media/products/crawler/sample.jpg"


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        user_api_base_url="https://user.test",
        crawler_journal_path=tmp_path / "jobs.sqlite3",
    )


@pytest.mark.parametrize(
    "crawler,source,code,category",
    [
        (import_kurly, "kurly", "907", "produce"),
        (import_cjthemarket, "cjthemarket", "0036", "ready-meal"),
        (import_oasis, "oasis", "1184", "dairy"),
    ],
)
def test_cli_uploads_and_saves_only_to_user(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    crawler: ModuleType,
    source: str,
    code: str,
    category: str,
) -> None:
    calls = []

    def handle(req: httpx.Request) -> httpx.Response:
        assert req.url.host == "user.test"
        if req.method == "GET":
            return httpx.Response(200, json=[])
        assert req.url.path == "/api/internal/crawler-product-batches"
        calls.append(json.loads(req.content))
        return httpx.Response(
            200, json={"items": [{"source_id": "123", "product_id": 5}]}
        )

    monkeypatch.setattr(
        user_api,
        "open_api",
        lambda url: httpx.Client(
            base_url=str(url), transport=httpx.MockTransport(handle)
        ),
    )
    monkeypatch.setattr(crawler, "load_settings", lambda: settings)
    monkeypatch.setattr(user_api, "open_storage", Mock())
    up = Mock(return_value=UPLOADED)
    monkeypatch.setattr(user_api, "upload_image", up)
    monkeypatch.setattr(
        crawler,
        "collect_products",
        Mock(
            return_value={
                code: [
                    Product("123", "상품", 3000, IMAGE, 4000, 25),
                    Product("456", "이미지 없음", 1000),
                ],
            }
        ),
    )
    monkeypatch.setattr(sys, "argv", ["crawler", "--category", code])
    assert crawler.main() == 0
    assert up.call_args.args[2:] == (source, "123", IMAGE)
    assert calls == [
        {
            "source": source,
            "items": [
                {
                    "source_id": "123",
                    "name": "상품",
                    "list_price": 3000,
                    "category_code": category,
                    "image_url": UPLOADED,
                }
            ],
        }
    ]
    with closing(user_api.open_journal(settings)) as journal:
        assert journal.execute("SELECT count(*) FROM catalog_batches").fetchone() == (
            0,
        )


def test_failed_batch_resumes_without_new_upload(monkeypatch, settings) -> None:
    calls = []

    def handle(req: httpx.Request) -> httpx.Response:
        calls.append(json.loads(req.content))
        if len(calls) <= user_api.ATTEMPTS:
            return httpx.Response(503)
        return httpx.Response(
            200, json={"items": [{"source_id": "123", "product_id": 5}]}
        )

    monkeypatch.setattr(
        user_api,
        "open_api",
        lambda url: httpx.Client(
            base_url=str(url), transport=httpx.MockTransport(handle)
        ),
    )
    monkeypatch.setattr(user_api, "sleep", Mock())
    monkeypatch.setattr(user_api, "open_storage", Mock())
    up = Mock(return_value=UPLOADED)
    monkeypatch.setattr(user_api, "upload_image", up)
    with pytest.raises(CrawlerError, match="503"):
        user_api.save_product_batches(
            settings, "kurly", [("produce", Product("123", "상품", 1000, IMAGE))]
        )
    assert user_api.resume_product_batches(settings, "kurly") == 1
    assert user_api.resume_product_batches(settings, "kurly") == 0
    assert all(call == calls[0] for call in calls)
    up.assert_called_once()


def test_legacy_journal_is_preserved(settings: Settings) -> None:
    with closing(user_api.open_journal(settings)) as journal, httpx.Client() as client:
        with journal:
            journal.execute(
                "INSERT INTO batches (source, payload, links) VALUES (?, ?, ?)",
                ("kurly", '{"broadcast_id": 101}', "[5]"),
            )
        with pytest.raises(CrawlerError, match="구버전"):
            user_api.finish_batches(journal, client, "kurly")
        assert journal.execute("SELECT payload, links FROM batches").fetchall() == [
            ('{"broadcast_id": 101}', "[5]")
        ]


def test_copies_require_separate_test_database() -> None:
    with pytest.raises(CrawlerError, match="CRAWLER_TEST_DB_URL"):
        Settings(_env_file=None).for_test_copies()
    with pytest.raises(CrawlerError, match="_test"):
        Settings(
            _env_file=None, crawler_test_db_url="mysql://host/enshora_user"
        ).for_test_copies()
    assert (
        Settings(_env_file=None, crawler_test_db_url="sqlite://")
        .for_test_copies()
        .get_database_url()
        .drivername
        == "sqlite"
    )
