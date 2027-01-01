import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine

from scripts.crawlers import (
    import_cjthemarket,
    import_kurly,
    import_oasis,
    initial_load,
)
from scripts.crawlers.config import CrawlerError, Settings
from scripts.crawlers.storage import Product


@pytest.mark.parametrize(
    "crawler,source,code,category",
    [
        (import_kurly, "kurly", "907", "produce"),
        (import_cjthemarket, "cjthemarket", "0036", "ready-meal"),
        (import_oasis, "oasis", "1184", "dairy"),
    ],
)
def test_local_cli_preview_and_apply(
    monkeypatch: pytest.MonkeyPatch,
    crawler: ModuleType,
    source: str,
    code: str,
    category: str,
) -> None:
    item = Product("123", "상품", 3000, "https://images.test/p.jpg")
    monkeypatch.setattr(crawler, "collect_products", Mock(return_value={code: [item]}))
    resume = Mock(side_effect=AssertionError("User API 호출"))
    monkeypatch.setattr(crawler, "resume_product_batches", resume)
    settings = Settings(_env_file=None)
    load = Mock(return_value=settings)
    save = Mock()
    monkeypatch.setattr(initial_load, "load_settings", load)
    monkeypatch.setattr(initial_load, "save_initial_products", save)
    args = [
        "crawler",
        "--category",
        code,
        "--local",
        "--limit",
        "5",
        "--stock-qty",
        "10",
    ]

    monkeypatch.setattr(sys, "argv", args)
    assert crawler.main() == 0
    monkeypatch.setattr(sys, "argv", args + ["--apply", "--dry-run"])
    assert crawler.main() == 0
    load.assert_not_called()
    save.assert_not_called()

    monkeypatch.setattr(sys, "argv", args + ["--apply"])
    assert crawler.main() == 0
    save.assert_called_once_with(settings, source, [(category, item)], 5, 10)
    resume.assert_not_called()


def test_initial_load_requires_its_own_user_database_url() -> None:
    settings = Settings(_env_file=None, db_url="mysql://db/enshora_user")
    with pytest.raises(CrawlerError, match="CRAWLER_INITIAL_DB_URL"):
        settings.for_initial_load()
    settings = Settings(
        _env_file=None, crawler_initial_db_url="mysql://db/enshora_test"
    )
    with pytest.raises(CrawlerError, match="enshora_user"):
        settings.for_initial_load()


@pytest.mark.parametrize(
    "crawler,source,amount",
    [
        (import_kurly, "kurly", ["2,400원"]),
        (import_cjthemarket, "cjthemarket", "2,400"),
        (import_oasis, "oasis", "2,400원"),
    ],
)
def test_initial_load_saves_prices_stock_and_skips_existing_products(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    crawler: ModuleType,
    source: str,
    amount: str | list[str],
) -> None:
    settings = Settings(_env_file=None, db_url=f"sqlite:///{tmp_path / 'initial.db'}")
    monkeypatch.setattr(Settings, "for_initial_load", lambda self: settings)
    engine = create_engine(settings.get_database_url())
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE categories (id INTEGER PRIMARY KEY, code TEXT)"
        )
        conn.exec_driver_sql("INSERT INTO categories VALUES (1, 'produce')")
        conn.exec_driver_sql("""
            CREATE TABLE products (
                id INTEGER PRIMARY KEY, product_key TEXT UNIQUE, name TEXT,
                list_price INTEGER, discount_rate INTEGER NOT NULL DEFAULT 0,
                category_id INTEGER, image_url TEXT, stock_qty INTEGER
            )
        """)
    image = f"/media/products/crawler/{source}-sample.jpg"
    upload = Mock(return_value=image)
    monkeypatch.setattr(initial_load, "open_storage", Mock())
    monkeypatch.setattr(initial_load, "upload_image", upload)

    items = []
    for source_id, original, rate in [
        ("123", "3,000", "20%"),
        ("124", "3,000", ""),
        ("125", "", ""),
        ("126", "3,000", "쿠폰 20%"),
    ]:
        path = f"/goods/{source_id}" if source == "kurly" else source_id
        product = crawler.parse_card(
            path, "감자", amount, "https://images.test/p.jpg", original, rate
        )
        assert product is not None
        items.append(("produce", product))

    assert initial_load.save_initial_products(settings, source, items, None, 10) == 4
    assert initial_load.save_initial_products(settings, source, items, None, 99) == 0
    assert upload.call_count == 4
    with engine.connect() as conn:
        assert conn.exec_driver_sql(
            """
            SELECT product_key, list_price, discount_rate, category_id, image_url, stock_qty
            FROM products ORDER BY product_key
            """
        ).all() == [
            (f"{source}:123", 3000, 20, 1, image, 10),
            (f"{source}:124", 2400, 0, 1, image, 10),
            (f"{source}:125", 2400, 0, 1, image, 10),
            (f"{source}:126", 2400, 0, 1, image, 10),
        ]
    engine.dispose()
