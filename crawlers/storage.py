import logging
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Connection, text
from user.product.product_images import IMAGE_ROUTE, find_broadcast_image

from crawlers.product_import_copies import save_test_copies

LOGGER = logging.getLogger(__name__)
MAX_IMAGE_URL_LENGTH = 2048


@dataclass(frozen=True)
class Product:
    source_id: str
    name: str
    price: int
    image_url: str | None = None


def clean_image_url(url: str | None) -> str | None:
    """원 상품 이미지로 저장할 수 있는 HTTPS 주소만 반환합니다."""
    url = (url or "").strip()
    if not url.startswith("https://") or len(url) > MAX_IMAGE_URL_LENGTH:
        return None
    return url


def save_products(
    connection: Connection,
    products: dict[str, list[Product]],
    image_dir: Path,
    *,
    copies: int | None = None,
    category_keys: dict[str, str],
    source: str = "kurly",
) -> None:
    rows: list[dict[str, str | int]] = []
    for code, category_products in products.items():
        if not category_products:
            continue
        broadcast_key = category_keys[code]
        broadcast_id = connection.execute(
            text(
                "SELECT id FROM live_broadcasts WHERE broadcast_key = :key FOR UPDATE"
            ),
            {"key": broadcast_key},
        ).scalar_one_or_none()
        if broadcast_id is None:
            raise ValueError(f"방송 키 {broadcast_key}를 찾지 못했습니다.")
        find_broadcast_image(image_dir, broadcast_id)
        broadcast_image_url = "/api/products" + IMAGE_ROUTE.format(
            broadcast_id=broadcast_id
        )
        for product in category_products:
            rows.append(
                {
                    "product_key": f"{source}:{broadcast_id}:{product.source_id}",
                    "broadcast_id": broadcast_id,
                    "broadcast_key": broadcast_key,
                    "name": product.name,
                    "price": product.price,
                    "image_url": product.image_url or broadcast_image_url,
                }
            )
    write_rows(connection, rows, copies)


def write_rows(
    connection: Connection, rows: list[dict[str, str | int]], copies: int | None
) -> int:
    if not rows:
        return 0
    if copies is not None:
        run_id = save_test_copies(connection, rows, copies)
        LOGGER.info("\ud14c\uc2a4\ud2b8 \uc2e4\ud589 ID %s", run_id)
        return len(rows) * copies
    connection.execute(
        text(
            """
            INSERT INTO live_products
                (product_key, broadcast_id, broadcast_key, name, price, image_url)
            VALUES (:product_key, :broadcast_id, :broadcast_key, :name, :price, :image_url)
            ON DUPLICATE KEY UPDATE
                broadcast_key = VALUES(broadcast_key),
                name = VALUES(name),
                price = VALUES(price),
                -- 이번에 원 상품 이미지를 못 찾았으면 이미 저장된 주소를 유지합니다.
                image_url = IF(
                    VALUES(image_url) LIKE '/%' AND image_url IS NOT NULL,
                    image_url,
                    VALUES(image_url)
                ),
                updated_at = CURRENT_TIMESTAMP
            """
        ),
        rows,
    )
    return len(rows)
