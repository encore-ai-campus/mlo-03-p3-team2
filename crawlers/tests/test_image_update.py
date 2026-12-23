import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest
from app.core.config import Settings
from sqlalchemy import Engine, create_engine, text

from crawlers import image_update, import_cjthemarket, import_kurly, import_oasis
from crawlers.storage import Product

SHARED = "/api/products/images/{}"
SOURCE_IMAGE = "https://image.test/new.jpg"


@pytest.fixture
def engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    url = f"sqlite:///{(tmp_path / 'products.db').as_posix()}"
    monkeypatch.setattr(
        image_update,
        "load_settings",
        lambda: Settings(_env_file=None, database_url=url),
    )
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text("CREATE TABLE live_broadcasts (id INTEGER, broadcast_key TEXT)")
        )
        connection.execute(
            text(
                "CREATE TABLE live_products (product_key TEXT, broadcast_id INTEGER, "
                "name TEXT, price INTEGER, image_url TEXT)"
            )
        )
        connection.execute(
            text("INSERT INTO live_broadcasts VALUES (:id, :key)"),
            [
                {"id": 1, "key": "KURLY_907_VEGETABLE"},
                {"id": 2, "key": "KURLY_908_FRUIT_GRAIN"},
                {"id": 37, "key": "OASIS_53_HMR"},
            ],
        )
        connection.execute(
            text("INSERT INTO live_products VALUES (:key, :id, '옛 이름', 100, :url)"),
            [
                {
                    "key": f"{source}:{id_}:{number}",
                    "id": id_,
                    "url": SHARED.format(id_),
                }
                for source, id_ in (
                    ("kurly", 1),
                    ("kurly", 2),
                    ("cjthemarket", 17),
                    ("oasis", 37),
                )
                for number in (1, 2)
            ],
        )
    yield engine
    engine.dispose()


def read_rows(engine: Engine) -> dict[str, tuple[str, int, str]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT product_key, name, price, image_url FROM live_products")
        )
        return {key: (name, price, url) for key, name, price, url in rows}


def run(
    monkeypatch: pytest.MonkeyPatch, crawler: ModuleType, category: str, *options: str
) -> int:
    monkeypatch.setattr(
        sys, "argv", ["crawler", "--category", category, "--images-only", *options]
    )
    return crawler.main()


@pytest.mark.parametrize(
    ("crawler", "category", "prefix"),
    [(import_kurly, "907", "kurly:1"), (import_cjthemarket, "0036", "cjthemarket:17")],
)
def test_changes_only_image_of_stored_products(
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    crawler: ModuleType,
    category: str,
    prefix: str,
) -> None:
    before = read_rows(engine)
    products = [
        Product("1", "새 이름", 999, SOURCE_IMAGE),
        Product("2", "이미지 없음", 999),
        Product("3", "새 상품", 999, SOURCE_IMAGE),
    ]
    monkeypatch.setattr(
        crawler, "collect_products", Mock(return_value={category: products})
    )

    assert run(monkeypatch, crawler, category, "--dry-run") == 0
    assert read_rows(engine) == before
    assert run(monkeypatch, crawler, category) == 0
    assert read_rows(engine) == {
        **before,
        f"{prefix}:1": ("옛 이름", 100, SOURCE_IMAGE),
    }


def test_oasis_builds_image_urls_without_reading_lists(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    collect_products = Mock()
    monkeypatch.setattr(import_oasis, "collect_products", collect_products)

    assert run(monkeypatch, import_oasis, "53") == 0
    collect_products.assert_not_called()
    rows = read_rows(engine)
    assert rows["oasis:37:1"] == (
        "옛 이름",
        100,
        "https://oasisprodproduct.edge.naverncp.com/1/thumb/300",
    )


def test_keeps_finished_categories_when_later_one_fails(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        import_kurly,
        "collect_products",
        Mock(
            side_effect=[
                {"907": [Product("1", "감자", 1, SOURCE_IMAGE)]},
                ValueError("접근 실패"),
            ]
        ),
    )

    assert run(monkeypatch, import_kurly, "907", "--category", "908") == 1
    rows = read_rows(engine)
    assert rows["kurly:1:1"][2] == SOURCE_IMAGE
    assert rows["kurly:2:1"][2] == SHARED.format(2)


def test_rejects_test_copies(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit):
        run(monkeypatch, import_kurly, "907", "--copies", "2")
