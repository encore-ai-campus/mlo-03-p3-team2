from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import Connection, bindparam, text

from live.db import Conn, require_writable
from live.errors import AppError

Id = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
router = APIRouter(prefix="/api/internal", include_in_schema=False)


class BroadcastInfo(BaseModel):
    broadcast_id: int
    channel_id: int
    thumbnail_url: str | None
    product_ids: list[int]


class LinkBatch(BaseModel):
    broadcast_id: Id
    product_ids: list[Id] = Field(min_length=1, max_length=1000)


class ProductLink(BaseModel):
    product_id: int
    display_order: int


def read_broadcast(
    conn: Connection,
    broadcast_id: int | None,
    route_key: str | None,
    lock: bool = False,
) -> dict:
    sql = """
        SELECT   id AS broadcast_id
               , channel_id
               , thumbnail_url
        FROM     broadcasts
    """
    sql += " WHERE id = :key" if broadcast_id is not None else " WHERE route_key = :key"
    if lock and conn.dialect.name != "sqlite":
        sql += " FOR UPDATE"
    row = (
        conn.execute(
            text(sql), {"key": broadcast_id if broadcast_id is not None else route_key}
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AppError(404, "NOT_FOUND", "대상 방송을 찾을 수 없습니다.")
    return dict(row)


def read_links(conn: Connection, broadcast_id: int) -> dict[int, int]:
    return dict(
        conn.execute(
            text("""
        SELECT   product_id
               , display_order
        FROM     broadcast_products
        WHERE    broadcast_id = :id
        ORDER BY display_order
    """),
            {"id": broadcast_id},
        )
        .tuples()
        .all()
    )


@router.get("/crawler-broadcasts", response_model=BroadcastInfo)
def broadcast(
    conn: Conn,
    broadcast_id: Annotated[int | None, Query(gt=0, le=2**63 - 1)] = None,
    broadcast_key: Annotated[str | None, Query(min_length=1, max_length=50)] = None,
) -> BroadcastInfo:
    if (broadcast_id is None) == (broadcast_key is None):
        raise AppError(
            422, "VALIDATION_ERROR", "방송 ID 또는 키 중 하나를 지정해 주세요."
        )
    info = read_broadcast(conn, broadcast_id, broadcast_key)
    return BroadcastInfo(
        **info, product_ids=list(read_links(conn, info["broadcast_id"]))
    )


@router.post(
    "/crawler-broadcast-products",
    response_model=list[ProductLink],
    dependencies=[Depends(require_writable)],
)
def link_products(batch: LinkBatch, conn: Conn) -> list[ProductLink]:
    if len(set(batch.product_ids)) != len(batch.product_ids):
        raise AppError(422, "VALIDATION_ERROR", "상품 ID는 중복될 수 없습니다.")
    info = read_broadcast(conn, batch.broadcast_id, None, lock=True)
    links = read_links(conn, batch.broadcast_id)
    new_ids = [
        product_id for product_id in batch.product_ids if product_id not in links
    ]
    if new_ids:
        query = text("""
            SELECT   id
                   , channel_id
                   , is_deleted
            FROM     product_catalog
            WHERE    id IN :ids
        """).bindparams(bindparam("ids", expanding=True))
        products = conn.execute(query, {"ids": new_ids}).all()
        if any(
            is_deleted or channel_id != info["channel_id"]
            for _, channel_id, is_deleted in products
        ):
            raise AppError(
                409, "PRODUCT_NOT_LINKABLE", "방송에 연결할 수 없는 상품입니다."
            )
        if len(products) != len(new_ids):
            raise AppError(
                503, "PRODUCT_CATALOG_PENDING", "상품 조회본 반영을 기다려 주세요."
            )
        last_order = max(links.values(), default=0)
        if last_order + len(new_ids) > 65535:
            raise AppError(
                409, "DATA_CONFLICT", "방송 상품의 노출 순서 한도를 초과했습니다."
            )
        new_links = dict(
            zip(
                new_ids,
                range(last_order + 1, last_order + 1 + len(new_ids)),
                strict=True,
            )
        )
        conn.execute(
            text("""
            INSERT INTO broadcast_products (broadcast_id, product_id, display_order)
            VALUES      (:broadcast_id, :product_id, :display_order)
        """),
            [
                {
                    "broadcast_id": batch.broadcast_id,
                    "product_id": product_id,
                    "display_order": order,
                }
                for product_id, order in new_links.items()
            ],
        )
        links.update(new_links)
    return [
        ProductLink(product_id=product_id, display_order=links[product_id])
        for product_id in batch.product_ids
    ]
