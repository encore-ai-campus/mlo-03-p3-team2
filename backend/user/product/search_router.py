from typing import Annotated

from fastapi import APIRouter, Query, Request

from user.product.router import CatalogLayout
from user.product.schemas import ProductKeyword, ProductSearchComparison
from user.product.service import compare_elasticsearch_search, compare_mariadb_search

router = APIRouter(prefix="/search", tags=["라이브 상품 검색 비교"])


@router.get(
    "/mariadb", response_model=ProductSearchComparison, summary="MariaDB 상품 검색"
)
def search_mariadb(
    request: Request,
    layout: CatalogLayout,
    q: Annotated[ProductKeyword, Query()],
    size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ProductSearchComparison:
    return compare_mariadb_search(request.app.state.database, q, size, layout)


@router.get(
    "/es", response_model=ProductSearchComparison, summary="Elasticsearch 상품 검색"
)
def search_elasticsearch(
    request: Request,
    q: Annotated[ProductKeyword, Query()],
    size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ProductSearchComparison:
    return compare_elasticsearch_search(
        request.app.state.elasticsearch_products, q, size
    )
