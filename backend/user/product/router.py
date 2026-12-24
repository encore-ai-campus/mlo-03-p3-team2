from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import Connection

from app.core.config import ProductDbLayout
from app.core.errors import AppError
from app.db.connection import get_connection
from user.auth.schemas import ErrorResponse
from user.product.product_images import IMAGE_ROUTE, find_broadcast_image
from user.product.repository import BroadcastRepository, ProductRepository
from user.product.schemas import (
    BroadcastSearchPage,
    ProductCreate,
    ProductDetail,
    ProductDetailResponse,
    ProductKeyword,
    ProductPage,
    ProductSearchPage,
    ProductUpdate,
)
from user.product.service import (
    BroadcastSearchService,
    ProductCatalogService,
    ProductManagementService,
    ProductSearchService,
)

router = APIRouter(tags=["라이브 상품"])

PRODUCT_WRITE_RESPONSES: dict[int | str, dict[str, Any]] = {
    code: {"model": ErrorResponse} for code in (404, 422, 503)
}


def get_product_db_layout(request: Request) -> ProductDbLayout:
    layout: ProductDbLayout = request.app.state.settings.product_db_layout
    return layout


CatalogLayout = Annotated[ProductDbLayout, Depends(get_product_db_layout)]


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
    layout: CatalogLayout,
) -> ProductSearchService:
    return ProductSearchService(ProductRepository(connection, layout))


def get_product_catalog_service(
    connection: Annotated[Connection, Depends(get_connection)],
    layout: CatalogLayout,
) -> ProductCatalogService:
    return ProductCatalogService(ProductRepository(connection, layout))


def get_product_management_service(
    request: Request,
    connection: Annotated[Connection, Depends(get_connection)],
    layout: CatalogLayout,
) -> ProductManagementService:
    return ProductManagementService(
        ProductRepository(connection, layout),
        BroadcastRepository(connection, layout),
        request.app.state.product_events,
    )


@router.post(
    "/products",
    response_model=ProductDetail,
    status_code=status.HTTP_201_CREATED,
    summary="라이브 상품 등록",
    responses={**PRODUCT_WRITE_RESPONSES, 409: {"model": ErrorResponse}},
)
def create_product(
    payload: ProductCreate,
    service: Annotated[
        ProductManagementService, Depends(get_product_management_service)
    ],
) -> ProductDetail:
    return service.create(payload)


@router.put(
    "/products/{product_id}",
    response_model=ProductDetail,
    summary="라이브 상품 수정",
    responses=PRODUCT_WRITE_RESPONSES,
)
def update_product(
    product_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    payload: ProductUpdate,
    service: Annotated[
        ProductManagementService, Depends(get_product_management_service)
    ],
) -> ProductDetail:
    return service.update(product_id, payload)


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


@router.get(
    "/products/{product_id}",
    response_model=ProductDetailResponse,
    summary="라이브 상품 상세 조회",
    responses={404: {"model": ErrorResponse}},
)
def get_product(
    product_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    service: Annotated[ProductCatalogService, Depends(get_product_catalog_service)],
) -> ProductDetailResponse:
    return service.get_product(product_id)


def get_broadcast_search_service(
    connection: Annotated[Connection, Depends(get_connection)],
    layout: CatalogLayout,
) -> BroadcastSearchService:
    return BroadcastSearchService(BroadcastRepository(connection, layout))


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
