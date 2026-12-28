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


def product_keys(source: str, broadcast_id: int, source_ids: list[str]) -> list[str]:
    keys = [f"{source}:{broadcast_id}:{source_id}" for source_id in source_ids]
    if any(len(key) > 50 for key in keys):
        raise AppError(422, "VALIDATION_ERROR", "상품 키는 50자 이하여야 합니다.")
    return keys


def stored_products(
    conn: Connection, source: str, broadcast_id: int
) -> list[StoredItem]:
    prefix = f"{source}:{broadcast_id}:"
    rows = conn.execute(
        text("""
            SELECT   id
                   , product_key
                   , image_url
            FROM     products
            WHERE    product_key LIKE :prefix
            ORDER BY id
        """),
        {"prefix": prefix + "%"},
    )
    return [
        StoredItem(
            source_id=key.removeprefix(prefix), product_id=product_id, image_url=url
        )
        for product_id, key, url in rows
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
    keys = product_keys(
        batch.source, batch.broadcast_id, [item.source_id for item in batch.items]
    )
    sql = "SELECT id FROM channels WHERE id = :id"
    if conn.dialect.name != "sqlite":
        sql += " FOR UPDATE"
    if conn.execute(text(sql), {"id": batch.channel_id}).scalar_one_or_none() is None:
        raise AppError(409, "DATA_CONFLICT", "상품 채널을 찾을 수 없습니다.")
    existing = product_ids(conn, keys)
    inserts, updates = [], []
    for key, item in zip(keys, batch.items, strict=True):
        row = {
            "product_key": key,
            "channel_id": batch.channel_id,
            "name": item.name,
            "list_price": item.list_price,
            "image_url": item.image_url,
            "thumbnail": batch.thumbnail_url,
        }
        (updates if key in existing else inserts).append(row)
    if inserts:
        conn.execute(
            text("""
                INSERT INTO products (product_key, channel_id, name, list_price, image_url)
                VALUES      (:product_key, :channel_id, :name, :list_price, COALESCE(:image_url, :thumbnail))
            """),
            inserts,
        )
    if updates:
        conn.execute(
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
    saved = product_ids(conn, keys) if inserts else existing
    return SavedBatch(
        broadcast_id=batch.broadcast_id,
        items=[
            SavedItem(source_id=item.source_id, product_id=saved[key])
            for key, item in zip(keys, batch.items, strict=True)
        ],
    )


def save_images(conn: Connection, batch: CrawlerBatch[ImageItem]) -> SavedImages:
    keys = product_keys(
        batch.source, batch.broadcast_id, [item.source_id for item in batch.items]
    )
    sql = text("""
        SELECT   p.product_key
               , p.id
        FROM     products p
        JOIN     broadcast_product_catalog bp
        ON       bp.product_id = p.id
        JOIN     broadcast_catalog b
        ON       b.id          = bp.broadcast_id
        WHERE    b.id          = :broadcast_id
        AND      b.is_deleted  = 0
        AND      bp.is_deleted = 0
        AND      p.product_key IN :keys
    """).bindparams(bindparam("keys", expanding=True))
    existing = dict(
        conn.execute(sql, {"broadcast_id": batch.broadcast_id, "keys": keys})
        .tuples()
        .all()
    )
    updates = [
        {"product_id": existing[key], "image_url": item.image_url}
        for key, item in zip(keys, batch.items, strict=True)
        if key in existing
    ]
    if updates:
        conn.execute(
            text("""
                UPDATE   products
                SET      image_url = :image_url
                WHERE    id        = :product_id
            """),
            updates,
        )
    return SavedImages(
        broadcast_id=batch.broadcast_id,
        matched_count=len(updates),
        skipped_count=len(keys) - len(updates),
    )
