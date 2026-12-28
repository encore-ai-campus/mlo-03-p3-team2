import json
import sys
from types import ModuleType
from unittest.mock import Mock

import httpx
import pytest
from pydantic import HttpUrl

from scripts.crawlers import (
    image_update,
    import_cjthemarket,
    import_kurly,
    import_oasis,
)
from scripts.crawlers.config import Settings
from scripts.crawlers.storage import Product

SOURCE_IMAGE = "https://images.test/new.jpg"


@pytest.fixture
def api_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    calls = []
    settings = Settings(
        _env_file=None,
        user_api_base_url=HttpUrl("https://user.test"),
        live_api_base_url=HttpUrl("https://live.test"),
    )
    monkeypatch.setattr(image_update, "load_settings", lambda: settings)

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/internal/crawler-broadcasts":
            broadcast_id = int(request.url.params.get("broadcast_id", "37"))
            return httpx.Response(
                200,
                json={
                    "broadcast_id": broadcast_id,
                    "channel_id": 1,
                    "thumbnail_url": None,
                    "product_ids": [1, 2],
                },
            )
        if request.url.path == "/api/internal/crawler-products":
            return httpx.Response(
                200,
                json=[
                    {"source_id": "1", "product_id": 1, "image_url": None},
                    {"source_id": "2", "product_id": 2, "image_url": None},
                    {"source_id": "3", "product_id": 3, "image_url": None},
                ],
            )
        assert request.method == "PATCH"
        assert request.url.path == "/api/internal/crawler-product-images"
        payload = json.loads(request.content)
        calls.append(payload)
        return httpx.Response(200, json={"matched_count": len(payload["items"])})

    def open_api(url: HttpUrl) -> httpx.Client:
        return httpx.Client(base_url=str(url), transport=httpx.MockTransport(respond))

    monkeypatch.setattr(image_update, "open_api", open_api)
    return calls


def run(
    monkeypatch: pytest.MonkeyPatch, crawler: ModuleType, category: str, *options: str
) -> int:
    monkeypatch.setattr(
        sys, "argv", ["crawler", "--category", category, "--images-only", *options]
    )
    return crawler.main()


@pytest.mark.parametrize(
    ("crawler", "category", "source", "broadcast_id"),
    [
        (import_kurly, "907", "kurly", 37),
        (import_cjthemarket, "0036", "cjthemarket", 17),
    ],
)
def test_changes_only_images_of_linked_products(
    monkeypatch: pytest.MonkeyPatch,
    crawler: ModuleType,
    category: str,
    source: str,
    broadcast_id: int,
    api_calls: list[dict],
) -> None:
    monkeypatch.setattr(
        crawler,
        "collect_products",
        Mock(
            return_value={
                category: [
                    Product("1", "새 이름", 999, SOURCE_IMAGE),
                    Product("2", "이미지 없음", 999),
                    Product("3", "미연결", 999, SOURCE_IMAGE),
                ]
            }
        ),
    )
    assert run(monkeypatch, crawler, category, "--dry-run") == 0
    assert api_calls == []
    assert run(monkeypatch, crawler, category) == 0
    assert api_calls == [
        {
            "source": source,
            "broadcast_id": broadcast_id,
            "items": [{"source_id": "1", "image_url": SOURCE_IMAGE}],
        }
    ]


def test_oasis_builds_image_urls_without_reading_lists(
    monkeypatch: pytest.MonkeyPatch, api_calls: list[dict]
) -> None:
    collect_products = Mock()
    monkeypatch.setattr(import_oasis, "collect_products", collect_products)
    assert run(monkeypatch, import_oasis, "53") == 0
    collect_products.assert_not_called()
    assert {item["source_id"] for item in api_calls[0]["items"]} == {"1", "2"}
    assert api_calls[0]["items"][0]["image_url"].startswith(
        "https://oasisprodproduct.edge.naverncp.com/"
    )


def test_rejects_test_copies(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit):
        run(monkeypatch, import_kurly, "907", "--copies", "2")
