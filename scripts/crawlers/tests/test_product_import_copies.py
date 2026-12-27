from types import ModuleType

import pytest
from sqlalchemy import Connection, text

from scripts.crawlers import import_cjthemarket, import_kurly


@pytest.mark.parametrize(
    ("crawler", "code"),
    [(import_kurly, "907"), (import_cjthemarket, "0036")],
)
def test_copies_insert_distinct_rows_on_each_run(
    crawler: ModuleType,
    code: str,
    conn: Connection,
) -> None:
    products = {
        code: [
            crawler.Product("123", "A" * 160, 4500),
            crawler.Product("124", "B", 900),
        ]
    }
    statement = text("""
        SELECT   p.product_key
               , p.name
               , p.list_price
        FROM     products p
        JOIN     broadcast_products bp
        ON       bp.product_id = p.id
        ORDER BY bp.display_order
    """)
    crawler.save_products(conn, products, copies=10)
    rows = conn.execute(statement).all()
    assert len(rows) == 20
    keys = {row.product_key for row in rows}
    assert len(keys) == 20
    assert all(key.startswith("test:") and len(key) <= 50 for key in keys)
    assert len({key.split(":")[1] for key in keys}) == 1
    assert rows[0].name.endswith(" [테스트 1]")
    assert rows[1].name.endswith(" [테스트 1]")
    assert rows[2].name.endswith(" [테스트 2]")
    assert rows[18].name.endswith(" [테스트 10]")
    assert all(len(row.name) <= 160 for row in rows)
    assert [row.list_price for row in rows] == [4500, 900] * 10

    crawler.save_products(conn, products, copies=10)
    all_keys = conn.execute(statement).scalars().all()
    assert len(all_keys) == 40
    assert keys.isdisjoint(all_keys[20:])
