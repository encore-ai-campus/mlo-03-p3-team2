"""이미 저장된 상품의 이미지 주소만 갱신합니다."""

import logging
from collections.abc import Callable, Iterable

from app.db.connection import Database
from sqlalchemy import Connection, text

from crawlers.config import load_settings
from crawlers.storage import Product

LOGGER = logging.getLogger(__name__)

# 카테고리 코드와 저장된 상품번호를 받아 상품번호별 이미지 주소를 반환합니다.
ImageReader = Callable[[str, set[str]], dict[str, str]]


def product_images(products: Iterable[Product]) -> dict[str, str]:
    return {
        product.source_id: product.image_url
        for product in products
        if product.image_url is not None
    }


def load_broadcast_ids(
    connection: Connection, category_keys: dict[str, str]
) -> dict[str, int]:
    broadcast_ids = {}
    for code, broadcast_key in category_keys.items():
        broadcast_id = connection.execute(
            text("SELECT id FROM live_broadcasts WHERE broadcast_key = :key"),
            {"key": broadcast_key},
        ).scalar_one_or_none()
        if broadcast_id is None:
            raise ValueError(f"방송 키 {broadcast_key}를 찾지 못했습니다.")
        broadcast_ids[code] = broadcast_id
    return broadcast_ids


def load_stored_images(
    connection: Connection, source: str, broadcast_id: int
) -> dict[str, str | None]:
    prefix = f"{source}:{broadcast_id}:"
    rows = connection.execute(
        text(
            "SELECT product_key, image_url FROM live_products "
            "WHERE broadcast_id = :broadcast_id AND product_key LIKE :pattern"
        ),
        {"broadcast_id": broadcast_id, "pattern": f"{prefix}%"},
    )
    return {key.removeprefix(prefix): image_url for key, image_url in rows}


def save_images(
    connection: Connection, source: str, broadcast_id: int, images: dict[str, str]
) -> None:
    connection.execute(
        text(
            "UPDATE live_products SET image_url = :image_url "
            "WHERE product_key = :product_key"
        ),
        [
            {
                "product_key": f"{source}:{broadcast_id}:{source_id}",
                "image_url": image_url,
            }
            for source_id, image_url in images.items()
        ],
    )


def update_images(
    source: str,
    categories: Iterable[str],
    read_images: ImageReader,
    *,
    category_keys: dict[str, str] | None = None,
    broadcast_ids: dict[str, int] | None = None,
    dry_run: bool = False,
) -> None:
    """카테고리마다 따로 저장해 중간에 실패해도 앞선 결과를 남깁니다."""
    database = Database(load_settings())
    try:
        engine = database.get_engine()
        if broadcast_ids is None:
            with engine.connect() as connection:
                broadcast_ids = load_broadcast_ids(connection, category_keys or {})
        for code in categories:
            broadcast_id = broadcast_ids[code]
            with engine.connect() as connection:
                stored = load_stored_images(connection, source, broadcast_id)
            if not stored:
                LOGGER.info("%s 카테고리에 저장된 상품이 없어 건너뜁니다.", code)
                continue
            # 목록을 읽는 동안에는 DB 연결을 잡아 두지 않습니다.
            images = read_images(code, set(stored))
            changed = {
                source_id: image_url
                for source_id, image_url in images.items()
                if source_id in stored and stored[source_id] != image_url
            }
            if changed and not dry_run:
                with engine.begin() as connection:
                    save_images(connection, source, broadcast_id, changed)
            missing = sum(
                not (url or "").startswith("https://")
                for url in (stored | changed).values()
            )
            LOGGER.info(
                "%s 카테고리 저장 상품 %s개 중 이미지 %s개 %s, 원본 이미지 없음 %s개",
                code,
                len(stored),
                len(changed),
                "갱신 예정" if dry_run else "갱신",
                missing,
            )
    finally:
        database.dispose()
