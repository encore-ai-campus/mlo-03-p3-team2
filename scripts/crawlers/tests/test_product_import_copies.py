import pytest
from sqlalchemy import Connection, create_engine, text

from scripts.crawlers.categories import CATEGORY_CODES, classify
from scripts.crawlers.storage import Product, classified, save_copies


@pytest.mark.parametrize(
    "source,code,name,expected",
    [
        ("kurly", "918", "미분류", None),
        ("kurly", "722", "와인", None),
        ("cjthemarket", "0047", "서울 우유", "dairy"),
        ("cjthemarket", "0047", "콜드브루 커피", "drink"),
        ("cjthemarket", "0047", "제주 삼다수", "drink"),
        ("cjthemarket", "0047", "펩시 제로", "drink"),
        ("cjthemarket", "0047", "카누 미니", "drink"),
        ("cjthemarket", "0047", "햇반 보리차", "drink"),
        ("cjthemarket", "0048", "훈제 연어", "seafood"),
        ("cjthemarket", "0048", "닭 가슴살", "meat"),
        ("cjthemarket", "0048", "연어와 닭 모둠", None),
        ("cjthemarket", "0048", "유정란", "meat"),
        ("cjthemarket", "0048", "깐메추리알", "meat"),
        ("cjthemarket", "0048", "한돈 목살", "meat"),
        ("cjthemarket", "0048", "항정살", "meat"),
        ("cjthemarket", "0048", "절단주꾸미", "seafood"),
        ("cjthemarket", "0048", "절단낙지", "seafood"),
        ("cjthemarket", "0048", "햇미역", "seafood"),
        ("oasis", "7", "유산균", "health"),
        ("oasis", "7", "감귤 주스", "drink"),
        ("oasis", "7", "아카페라 라떼", "drink"),
        ("oasis", "7", "아카페라 아메리카노", "drink"),
        ("oasis", "7", "레몬에이드", "drink"),
        ("oasis", "7", "밀크씨슬", "health"),
        ("oasis", "7", "루테인", "health"),
        ("oasis", "7", "마그네슘", "health"),
        ("oasis", "7", "혼합 선물", None),
    ],
)
def test_food_mapping(source: str, code: str, name: str, expected: str | None) -> None:
    assert classify(source, code, name) == expected


def test_test_copies_are_classified_and_distinct() -> None:
    assert "722" not in CATEGORY_CODES["kurly"]
    item = Product("10", "감자", 1000, "https://example.test/1.jpg")
    rows = classified(
        "kurly", {"907": [item, Product("11", "이미지 없음", 900)], "908": [item]}
    )
    assert rows == [("produce", item)]
    with create_engine("sqlite://").begin() as conn:
        prepare_database(conn)
        assert save_copies(conn, rows, 2) == 2
        assert save_copies(conn, rows, 2) == 2
        stored = conn.execute(
            text("SELECT product_key, category_id FROM products")
        ).all()
        assert len({key for key, _ in stored}) == 4
        assert {category for _, category in stored} == {11}


def prepare_database(conn: Connection) -> None:
    conn.execute(text("CREATE TABLE categories (id INTEGER PRIMARY KEY, code TEXT)"))
    conn.execute(text("INSERT INTO categories VALUES (11, 'produce')"))
    conn.execute(
        text("""
        CREATE TABLE products (
            product_key TEXT UNIQUE, name TEXT, list_price INT, category_id INT, image_url TEXT
        )
    """)
    )
