from dataclasses import dataclass
from itertools import islice
from urllib.parse import urlsplit
from uuid import uuid4

from sqlalchemy import Connection, text

from .categories import LOGGER, classify
from .config import CrawlerError
from .product_import_copies import iter_test_rows

MAX_IMAGE_URL_LENGTH = 2048


@dataclass(frozen=True)
class Product:
    source_id: str
    name: str
    price: int
    image_url: str | None = None


def clean_image_url(url: str | None) -> str | None:
    url = (url or "").strip()
    if len(url) > MAX_IMAGE_URL_LENGTH or any(char.isspace() for char in url):
        return None
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
        return None
    return url


def classified(
    source: str, products: dict[str, list[Product]]
) -> list[tuple[str, Product]]:
    result = {}
    for code, items in products.items():
        for item in items:
            category = classify(source, code, item.name)
            if category and item.image_url:
                result.setdefault(item.source_id, (category, item))
            else:
                reason = "이미지 없음" if category else "분류 불가"
                LOGGER.info(
                    "%s 상품 %s 분류 %s 제외 (%s)", source, item.source_id, code, reason
                )
    return list(result.values())


def save_copies(
    conn: Connection, products: list[tuple[str, Product]], copies: int
) -> int:
    category_ids = dict(
        conn.execute(text("SELECT code, id FROM categories")).tuples().all()
    )
    if any(code not in category_ids for code, _ in products):
        raise CrawlerError("격리 테스트 DB에 식품 카테고리를 먼저 넣어 주세요.")
    rows = [
        {
            "name": item.name,
            "list_price": item.price,
            "category_id": category_ids[code],
            "image_url": item.image_url,
        }
        for code, item in products
    ]
    records = iter_test_rows(rows, copies, uuid4().hex, 0)
    while batch := list(islice(records, 1000)):
        conn.execute(
            text("""
                INSERT INTO products (product_key, name, list_price, category_id, image_url)
                VALUES      (:product_key, :name, :list_price, :category_id, :image_url)
            """),
            batch,
        )
    return len(rows) * copies
