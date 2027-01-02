from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from user.auth.dependencies import require_admin
from user.db import Conn, Cursor, Keyword, Limit

from . import repository
from .schemas import (
    Product,
    ProductDetail,
    ProductInput,
    ProductPage,
    ProductViewInput,
    SearchPage,
)

router = APIRouter(prefix="/products", tags=["상품"])
view_router = APIRouter(tags=["상품"])


@view_router.post("/product-views", status_code=204, response_model=None)
def record_view(view: ProductViewInput, conn: Conn) -> None:
    repository.record_view(conn, view)


@router.get("", response_model=ProductPage)
def products(
    conn: Conn,
    after_id: Cursor = 0,
    limit: Limit = 20,
    category: Annotated[str | None, Query(min_length=1, max_length=30)] = None,
) -> dict:
    return repository.products(conn, after_id, limit, category=category)


@router.get("/search", response_model=SearchPage)
def search(
    request: Request,
    conn: Conn,
    q: Keyword,
    after_id: Cursor = 0,
    limit: Limit = 20,
    offset: Cursor = 0,
    category: Annotated[str | None, Query(min_length=1, max_length=30)] = None,
) -> dict:
    return repository.search_products(
        request.app.state.product_search_es, conn, q, after_id, limit, offset, category
    )


@router.get("/{product_id}", response_model=ProductDetail)
def detail(product_id: int, conn: Conn) -> dict:
    return repository.detail(conn, product_id)


@router.post(
    "", response_model=Product, status_code=201, dependencies=[Depends(require_admin)]
)
def create(product: ProductInput, conn: Conn) -> dict:
    return repository.save(conn, product)


@router.put(
    "/{product_id}", response_model=Product, dependencies=[Depends(require_admin)]
)
def update(product_id: int, product: ProductInput, conn: Conn) -> dict:
    return repository.save(conn, product, product_id)
