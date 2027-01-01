from sqlalchemy import Connection, bindparam, text

from user.errors import AppError

from .crawler_schemas import (
    CrawlerBatch,
    ImageItem,
    ProductBatch,
    SavedBatch,
    SavedImages,
    SavedItem,
    StoredItem,
)


def stored_products(conn: Connection, source: str) -> list[StoredItem]:
    prefix = f"{source}:"
    rows = conn.execute(
        text("""
            SELECT   p.id AS product_id
                   , p.product_key
                   , p.image_url
                   , c.code AS category_code
            FROM     products p
            LEFT JOIN categories c
            ON       c.id = p.category_id
            WHERE    p.product_key LIKE :prefix
            ORDER BY p.id
        """),
        {"prefix": prefix + "%"},
    )
    return [
        StoredItem(
            source_id=source_id,
            product_id=product_id,
            image_url=image_url,
            category_code=category_code,
        )
        for product_id, key, image_url, category_code in rows
        if (source_id := key.removeprefix(prefix)).isascii() and source_id.isdigit()
    ]


def product_ids(conn: Connection, keys: list[str]) -> dict[str, int]:
    sql = text("""
        SELECT   product_key
               , id
        FROM     products
        WHERE    product_key IN :keys
    """).bindparams(bindparam("keys", expanding=True))
    return dict(conn.execute(sql, {"keys": keys}).tuples().all())


def save_products(conn: Connection, batch: ProductBatch) -> SavedBatch:
    codes = sorted({item.category_code for item in batch.items})
    query = text("""
        SELECT   code
               , id
        FROM     categories
        WHERE    code IN :codes
    """).bindparams(bindparam("codes", expanding=True))
    category_ids = dict(conn.execute(query, {"codes": codes}).tuples().all())
    if any(code not in category_ids for code in codes):
        raise AppError(422, "INVALID_CATEGORY", "등록된 상품 카테고리를 사용해 주세요.")

    rows = [
        {
            "product_key": f"{batch.source}:{item.source_id}",
            "name": item.name,
            "list_price": item.list_price,
            "category_id": category_ids[item.category_code],
            "image_url": item.image_url,
        }
        for item in batch.items
    ]
    conn.execute(
        text("""
            INSERT INTO products (product_key, name, list_price, category_id, image_url)
            VALUES      (:product_key, :name, :list_price, :category_id, :image_url)
            ON DUPLICATE KEY UPDATE
                     name        = VALUES(name)
                   , list_price  = VALUES(list_price)
                   , category_id = COALESCE(products.category_id, VALUES(category_id))
                   , image_url   = VALUES(image_url)
        """),
        rows,
    )
    saved = product_ids(conn, [row["product_key"] for row in rows])
    return SavedBatch(
        items=[
            SavedItem(source_id=item.source_id, product_id=saved[row["product_key"]])
            for item, row in zip(batch.items, rows, strict=True)
        ],
    )


def save_images(conn: Connection, batch: CrawlerBatch[ImageItem]) -> SavedImages:
    keys = [f"{batch.source}:{item.source_id}" for item in batch.items]
    existing = product_ids(conn, keys)
    updates = [
        {"product_id": existing[key], "image_url": item.image_url}
        for key, item in zip(keys, batch.items, strict=True)
        if key in existing
    ]
    if updates:
        conn.execute(
            text("""
                UPDATE products
                SET    image_url = :image_url
                WHERE  id        = :product_id
            """),
            updates,
        )
    return SavedImages(
        matched_count=len(updates),
        skipped_count=len(keys) - len(updates),
    )
