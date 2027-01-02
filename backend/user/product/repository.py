import logging
import re

import httpx
from sqlalchemy import Connection, bindparam, text

from user.db import page
from user.errors import AppError

from .schemas import ProductInput, ProductViewInput
from .search import MAX_PRODUCT_ID, search_index

logger = logging.getLogger(__name__)
_HANGUL_TERM = re.compile(r"[가-힣]+")
_RESULT_WINDOW = 10_000

_PRODUCT_WITH_BROADCAST = """
    SELECT   p.*
           , (SELECT   b.route_key
              FROM     broadcast_product_catalog bp
              JOIN     broadcast_catalog b
              ON       b.id          = bp.broadcast_id
              WHERE    bp.product_id = p.id
              AND      bp.is_deleted = 0
              AND      b.is_deleted  = 0
              ORDER BY bp.id
              LIMIT    1
             ) AS broadcast_key
    FROM     products p
"""

_PRODUCT_FILTER = """
    WHERE    p.name LIKE :pattern
    AND      (:category IS NULL OR p.category_id = (
                 SELECT   c.id
                 FROM     categories c
                 WHERE    c.code = :category
             ))
"""


def products(
    conn: Connection,
    after_id: int,
    limit: int,
    q: str = "",
    *,
    category: str | None = None,
    offset: int = 0,
) -> dict:
    filters = {"pattern": f"%{q.strip()}%", "category": category}
    total_count = None
    if q:
        total_count = conn.execute(
            text("SELECT COUNT(*) FROM products p" + _PRODUCT_FILTER), filters
        ).scalar_one()
        if offset >= total_count:
            return {**page([], limit), "total_count": total_count}

    sql = (
        _PRODUCT_WITH_BROADCAST
        + _PRODUCT_FILTER
        + """
        AND      p.id > :cursor
        ORDER BY p.id
        LIMIT    :size
        OFFSET   :offset
        """
    )
    items = [
        dict(row)
        for row in conn.execute(
            text(sql),
            filters | {"cursor": after_id, "size": limit + 1, "offset": offset},
        ).mappings()
    ]
    result = page(items, limit)
    if total_count is not None:
        result["total_count"] = total_count
    return result


def search_products(
    client: httpx.Client | None,
    conn: Connection,
    q: str,
    after_id: int,
    limit: int,
    offset: int,
    category: str | None,
) -> dict:
    term = q.strip()
    # 완성형 한글 외의 입력은 MariaDB LIKE의 와일드카드와 유니코드 비교를 유지합니다.
    if client is not None and _HANGUL_TERM.fullmatch(term):
        if offset + limit + 1 <= _RESULT_WINDOW and after_id <= MAX_PRODUCT_ID:
            result = _es_products(client, conn, term, after_id, limit, offset, category)
            if result is not None:
                return result
        else:
            logger.info("상품 검색 MariaDB 대체: Elasticsearch 조회 범위 초과")
    elif client is not None:
        logger.info("상품 검색 MariaDB 대체: LIKE 비교 호환성")
    return products(conn, after_id, limit, q, category=category, offset=offset)


def _es_products(
    client: httpx.Client,
    conn: Connection,
    term: str,
    after_id: int,
    limit: int,
    offset: int,
    category: str | None,
) -> dict | None:
    category_id = find_category_id(conn, category) if category is not None else None
    if category is not None and category_id is None:
        return {**page([], limit), "total_count": 0}
    try:
        hits, total_count = search_index(
            client, term, category_id, after_id, limit, offset
        )
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        logger.warning("상품 검색 MariaDB 대체: %s", type(exc).__name__)
        return None
    rows = products_by_ids(conn, [hit.id for hit in hits]) if hits else {}
    if any(
        hit.id not in rows
        or rows[hit.id]["name"] != hit.name
        or rows[hit.id]["category_id"] != hit.category_id
        for hit in hits
    ):
        logger.warning("상품 검색 MariaDB 대체: 색인과 원본 불일치")
        return None
    logger.debug("상품 검색 Elasticsearch 조회 성공")
    return {**page([rows[hit.id] for hit in hits], limit), "total_count": total_count}


def find_category_id(conn: Connection, category: str) -> int | None:
    return conn.execute(
        text("SELECT id FROM categories WHERE code = :category"),
        {"category": category},
    ).scalar_one_or_none()


def products_by_ids(conn: Connection, ids: list[int]) -> dict[int, dict]:
    sql = text(_PRODUCT_WITH_BROADCAST + "WHERE    p.id IN :ids").bindparams(
        bindparam("ids", expanding=True)
    )
    return {row["id"]: dict(row) for row in conn.execute(sql, {"ids": ids}).mappings()}


def detail(conn: Connection, product_id: int) -> dict:
    sql = """
        SELECT   p.*
               , b.route_key AS broadcast_key
               , b.title     AS broadcast_title
               , c.code      AS category_code
               , c.name      AS category_name
        FROM     products p
        LEFT JOIN categories c
        ON       c.id          = p.category_id
        LEFT JOIN broadcast_catalog b
        ON       b.id          = (SELECT   bp.broadcast_id
                                  FROM     broadcast_product_catalog bp
                                  JOIN     broadcast_catalog active
                                  ON       active.id      = bp.broadcast_id
                                  WHERE    bp.product_id  = p.id
                                  AND      bp.is_deleted  = 0
                                  AND      active.is_deleted = 0
                                  ORDER BY bp.id
                                  LIMIT    1)
        WHERE    p.id          = :product_id
        """
    row = conn.execute(text(sql), {"product_id": product_id}).mappings().first()
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    product = dict(row)
    if product["category_id"] is not None:
        sql = (
            _PRODUCT_WITH_BROADCAST
            + """
            WHERE    p.category_id = :category_id
            AND      p.id         <> :product_id
            ORDER BY p.id
            LIMIT    8
            """
        )
        params = {
            "category_id": product["category_id"],
            "product_id": product_id,
        }
        product["related_products"] = [
            dict(row) for row in conn.execute(text(sql), params).mappings()
        ]
    return product


def record_view(conn: Connection, view: ProductViewInput) -> None:
    params = view.model_dump(mode="json")
    conn.execute(
        text("""
            INSERT INTO product_views (view_id
                                     , product_id
                                     , broadcast_id
                                      )
            SELECT   :view_id
                   , p.id
                   , b.id
            FROM     products p
            JOIN     broadcast_product_catalog bp
            ON       bp.product_id = p.id
            JOIN     broadcast_catalog b
            ON       b.id          = bp.broadcast_id
            WHERE    p.id          = :product_id
            AND      b.id          = :broadcast_id
            AND      bp.is_deleted = 0
            AND      b.is_deleted  = 0
            LIMIT    1
            ON DUPLICATE KEY UPDATE view_id = product_views.view_id
        """),
        params,
    )
    recorded = conn.execute(
        text("""
            SELECT   product_id
                   , broadcast_id
            FROM     product_views
            WHERE    view_id = :view_id
        """),
        params,
    ).first()
    if recorded is None:
        raise AppError(404, "NOT_FOUND", "방송에 연결된 상품을 찾을 수 없습니다.")
    if (recorded.product_id, recorded.broadcast_id) != (
        view.product_id,
        view.broadcast_id,
    ):
        raise AppError(409, "PRODUCT_VIEW_CONFLICT", "이미 사용한 조회 ID입니다.")


def save(
    conn: Connection, product: ProductInput, product_id: int | None = None
) -> dict:
    values = product.model_dump()
    if product.category_id is not None:
        category_id = conn.execute(
            text("SELECT id FROM categories WHERE id = :category_id FOR UPDATE"),
            {"category_id": product.category_id},
        ).scalar_one_or_none()
        if category_id is None:
            raise AppError(422, "INVALID_CATEGORY", "상품 카테고리를 확인해 주세요.")
    if product_id is None:
        product_id = conn.execute(
            text("""
                INSERT INTO products (product_key
                                    , name
                                    , image_url
                                    , list_price
                                    , discount_rate
                                    , stock_qty
                                    , is_free_shipping
                                    , category_id
                                     )
                VALUES      (:product_key
                           , :name
                           , :image_url
                           , :list_price
                           , :discount_rate
                           , :stock_qty
                           , :is_free_shipping
                           , :category_id
                            )
            """),
            values,
        ).lastrowid
    else:
        conn.execute(
            text("""
                UPDATE   products
                SET      product_key      = :product_key
                       , name             = :name
                       , image_url        = :image_url
                       , list_price       = :list_price
                       , discount_rate    = :discount_rate
                       , stock_qty        = :stock_qty
                       , is_free_shipping = :is_free_shipping
                       , category_id      = CASE WHEN :has_category_id THEN :category_id
                                                 ELSE category_id END
                WHERE    id               = :id
            """),
            values
            | {
                "id": product_id,
                "has_category_id": "category_id" in product.model_fields_set,
            },
        )
    row = (
        conn.execute(text("SELECT * FROM products WHERE id = :id"), {"id": product_id})
        .mappings()
        .first()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "요청한 데이터를 찾을 수 없습니다.")
    return dict(row)
