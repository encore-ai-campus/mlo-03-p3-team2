from fastapi import APIRouter

from user.db import Conn

from . import crawler_repository
from .crawler_schemas import (
    CrawlerBatch,
    ImageItem,
    ProductBatch,
    SavedBatch,
    SavedImages,
    Source,
    StoredItem,
)

router = APIRouter(prefix="/internal", include_in_schema=False)


@router.get("/crawler-products", response_model=list[StoredItem])
def stored_products(conn: Conn, source: Source) -> list[StoredItem]:
    return crawler_repository.stored_products(conn, source)


@router.post("/crawler-product-batches", response_model=SavedBatch)
def save_products(batch: ProductBatch, conn: Conn) -> SavedBatch:
    return crawler_repository.save_products(conn, batch)


@router.patch("/crawler-product-images", response_model=SavedImages)
def save_images(batch: CrawlerBatch[ImageItem], conn: Conn) -> SavedImages:
    return crawler_repository.save_images(conn, batch)
