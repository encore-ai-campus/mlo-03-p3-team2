from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import FileResponse
from pydantic import StringConstraints
from sqlalchemy import Connection

from app.core.errors import AppError
from app.db.connection import get_connection
from app.live.product_images import IMAGE_ROUTE, find_broadcast_image
from app.live.repository import BroadcastRepository, ProductRepository
from app.live.schemas import BroadcastSearchPage, ProductPage, ProductSearchPage
from app.live.service import (
    BroadcastSearchService,
    ProductCatalogService,
    ProductSearchService,
)

router = APIRouter(tags=["라이브 상품"])
ProductKeyword = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


@router.get("/products" + IMAGE_ROUTE, response_class=FileResponse)
def get_product_image(
    request: Request, broadcast_id: Annotated[int, Path(ge=1)]
) -> FileResponse:
    directory = request.app.state.settings.live_product_image_dir
    if directory is not None:
        try:
            return FileResponse(find_broadcast_image(directory, broadcast_id))
        except (OSError, ValueError) as exc:
            raise AppError(
                404, "PRODUCT_IMAGE_NOT_FOUND", "방송 상품 이미지가 없습니다."
            ) from exc
    raise AppError(404, "PRODUCT_IMAGE_NOT_FOUND", "방송 상품 이미지가 없습니다.")


def get_product_search_service(
    connection: Annotated[Connection, Depends(get_connection)],
) -> ProductSearchService:
    return ProductSearchService(ProductRepository(connection))


def get_product_catalog_service(
    connection: Annotated[Connection, Depends(get_connection)],
) -> ProductCatalogService:
    return ProductCatalogService(ProductRepository(connection))


@router.get("/products", response_model=ProductPage, summary="라이브 상품 목록 조회")
def list_products(
    service: Annotated[ProductCatalogService, Depends(get_product_catalog_service)],
    after_id: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> ProductPage:
    return service.list_products(after_id, limit)


@router.get(
    "/products/search", response_model=ProductSearchPage, summary="라이브 상품명 검색"
)
def search_products(
    q: Annotated[ProductKeyword, Query()],
    service: Annotated[ProductSearchService, Depends(get_product_search_service)],
    after_id: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ProductSearchPage:
    return service.search(q, after_id, limit)


def get_broadcast_search_service(
    connection: Annotated[Connection, Depends(get_connection)],
) -> BroadcastSearchService:
    return BroadcastSearchService(BroadcastRepository(connection))


@router.get(
    "/live/broadcasts/search",
    response_model=BroadcastSearchPage,
    summary="방송 제목 검색",
)
def search_broadcasts(
    q: Annotated[ProductKeyword, Query()],
    service: Annotated[BroadcastSearchService, Depends(get_broadcast_search_service)],
    after_id: Annotated[int, Query(ge=0, le=18_446_744_073_709_551_615)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> BroadcastSearchPage:
    return service.search(q, after_id, limit)
