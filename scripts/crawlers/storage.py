import logging
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import islice
from uuid import uuid4

from sqlalchemy import Connection, bindparam, text

from scripts.crawlers.product_import_copies import iter_test_rows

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
    *,
    copies: int | None = None,
    category_keys: Mapping[str, str | int],
    source: str = "kurly",
) -> int:
    count = 0
    run_id = uuid4().hex if copies else None
    for code, items in products.items():
        if not items:
            continue
        key = category_keys[code]
        column = "id" if isinstance(key, int) else "route_key"
        sql = f"""
            SELECT   id
                   , channel_id
                   , thumbnail_url
            FROM     broadcasts
            WHERE    {column} = :key
        """
        if connection.dialect.name != "sqlite":
            sql += " FOR UPDATE"
        broadcast = connection.execute(text(sql), {"key": key}).mappings().one_or_none()
        if broadcast is None:
            raise ValueError(f"방송 {key}를 찾지 못했습니다.")
        broadcast_id = broadcast["id"]
        last_order = connection.execute(
            text("""
                SELECT   COALESCE(MAX(display_order), 0)
                FROM     broadcast_products
                WHERE    broadcast_id = :broadcast_id
            """),
            {"broadcast_id": broadcast_id},
        ).scalar_one()
        rows = [
            {
                "product_key": f"{source}:{broadcast_id}:{item.source_id}",
                "channel_id": broadcast["channel_id"],
                "name": item.name,
                "list_price": item.price,
                "image_url": item.image_url,
                "thumbnail": broadcast["thumbnail_url"],
            }
            for item in items
        ]
        records = (
            iter_test_rows(rows, copies, run_id, count)
            if copies and run_id
            else iter(rows)
        )
        while batch := list(islice(records, 1000)):
            last_order = write_rows(connection, broadcast_id, batch, last_order)
            count += len(batch)
    if run_id:
        LOGGER.info("테스트 실행 ID %s", run_id)
    return count


def write_rows(
    connection: Connection, broadcast_id: int, rows: list[dict], last_order: int
) -> int:
    sql = """
        SELECT   p.product_key
               , bp.id
        FROM     products p
        LEFT JOIN broadcast_products bp
        ON       bp.product_id   = p.id
        AND      bp.broadcast_id = :broadcast_id
        WHERE    p.product_key IN :keys
    """
    existing = dict(
        connection.execute(
            text(sql).bindparams(bindparam("keys", expanding=True)),
            {
                "broadcast_id": broadcast_id,
                "keys": [row["product_key"] for row in rows],
            },
        ).all()
    )
    inserts, updates, links = [], [], []
    for row in rows:
        key = row["product_key"]
        if key in existing:
            updates.append(row)
        else:
            inserts.append(row)
        if existing.get(key) is None:
            last_order += 1
            links.append(
                {
                    "broadcast_id": broadcast_id,
                    "product_key": key,
                    "display_order": last_order,
                }
            )
    if inserts:
        connection.execute(
            text("""
            INSERT INTO products (product_key
                                , channel_id
                                , name
                                , list_price
                                , image_url
                                 )
            VALUES      (:product_key
                       , :channel_id
                       , :name
                       , :list_price
                       , COALESCE(:image_url, :thumbnail)
                        )
        """),
            inserts,
        )
    if updates:
        connection.execute(
            text("""
            UPDATE   products
            SET      channel_id  = :channel_id
                   , name        = :name
                   , list_price  = :list_price
                   , image_url   = COALESCE(:image_url, image_url, :thumbnail)
            WHERE    product_key = :product_key
        """),
            updates,
        )
    if links:
        connection.execute(
            text("""
            INSERT INTO broadcast_products (broadcast_id, product_id, display_order)
            SELECT   :broadcast_id
                   , id
                   , :display_order
            FROM     products
            WHERE    product_key = :product_key
        """),
            links,
        )
    return last_order
