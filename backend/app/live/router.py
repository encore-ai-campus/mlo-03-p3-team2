from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import StringConstraints
from sqlalchemy import Connection

from app.db.connection import get_connection
from app.live.repository import ProductRepository
from app.live.schemas import ProductSearchPage
from app.live.service import ProductSearchService

router = APIRouter(prefix="/products", tags=["라이브 상품"])
ProductKeyword = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


def get_product_search_service(
    connection: Annotated[Connection, Depends(get_connection)],
) -> ProductSearchService:
    return ProductSearchService(ProductRepository(connection))


@router.get("/search", response_model=ProductSearchPage, summary="라이브 상품명 검색")
def search_products(
    q: Annotated[ProductKeyword, Query()],
    service: Annotated[ProductSearchService, Depends(get_product_search_service)],
    after_id: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ProductSearchPage:
    return service.search(q, after_id, limit)
