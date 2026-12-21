from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest

from crawlers import import_cjthemarket, import_kurly


@pytest.mark.parametrize(
    ("crawler", "code", "test_image", "broadcast_lookup"),
    [
        (import_kurly, "907", "01_907.png", 1),
        (import_cjthemarket, "0036", "17_0036.png", "CJ_RICE"),
    ],
)
def test_copies_insert_distinct_rows_on_each_run(
    crawler: ModuleType,
    code: str,
    test_image: str,
    broadcast_lookup: int | str,
    tmp_path: Path,
) -> None:
    (tmp_path / test_image).touch()
    connection = Mock()
    connection.execute.return_value.scalar_one_or_none.return_value = broadcast_lookup
    products = {
        code: [
            crawler.Product("123", "A" * 160, 4500),
            crawler.Product("124", "B", 900),
        ]
    }

    crawler.save_products(connection, products, tmp_path, copies=10)
    statement, rows = connection.execute.call_args.args
    assert "ON DUPLICATE KEY" not in str(statement)
    assert len(rows) == 20
    keys = {row["product_key"] for row in rows}
    assert len(keys) == 20
    assert all(key.startswith("test:") and len(key) <= 50 for key in keys)
    assert len({key.split(":")[1] for key in keys}) == 1
    assert rows[0]["name"].endswith(" [테스트 1]")
    assert rows[1]["name"].endswith(" [테스트 1]")
    assert rows[2]["name"].endswith(" [테스트 2]")
    assert rows[18]["name"].endswith(" [테스트 10]")
    assert all(len(row["name"]) <= 160 for row in rows)
    assert [row["price"] for row in rows] == [4500, 900] * 10

    crawler.save_products(connection, products, tmp_path, copies=10)
    assert keys.isdisjoint(
        row["product_key"] for row in connection.execute.call_args.args[1]
    )
