"""이미 저장된 상품의 이미지 주소만 갱신합니다."""

import logging
from collections.abc import Callable, Iterable, Mapping
from itertools import islice

from .config import CrawlerError, load_settings
from .storage import Product
from .user_api import BATCH_SIZE, open_api, request, stored_products

LOGGER = logging.getLogger(__name__)
ImageReader = Callable[[str, set[str]], dict[str, str]]


def product_images(products: Iterable[Product]) -> dict[str, str]:
    return {
        product.source_id: product.image_url
        for product in products
        if product.image_url is not None
    }


def update_images(
    source: str,
    categories: Iterable[str],
    read_images: ImageReader,
    *,
    category_keys: Mapping[str, str | int],
    dry_run: bool = False,
) -> None:
    settings = load_settings()
    with (
        open_api(settings.user_api_base_url) as user,
        open_api(settings.live_api_base_url) as live,
    ):
        for code in categories:
            broadcast_id, stored = stored_products(
                user, live, source, category_keys[code]
            )
            if not stored:
                LOGGER.info("%s 카테고리에 저장된 상품이 없어 건너뜁니다.", code)
                continue
            changed = {
                source_id: url
                for source_id, url in read_images(code, set(stored)).items()
                if source_id in stored and stored[source_id] != url
            }
            updated = 0
            if not dry_run:
                items = iter(
                    {"source_id": source_id, "image_url": url}
                    for source_id, url in changed.items()
                )
                while batch := list(islice(items, BATCH_SIZE)):
                    result = request(
                        user,
                        "PATCH",
                        "/api/internal/crawler-product-images",
                        json={
                            "source": source,
                            "broadcast_id": broadcast_id,
                            "items": batch,
                        },
                    )
                    updated += result["matched_count"]
                if updated != len(changed):
                    raise CrawlerError(
                        f"방송 {broadcast_id} 이미지 {updated}건 갱신. 방송 연결 조회본을 확인한 뒤 다시 실행해 주세요."
                    )
            LOGGER.info(
                "%s 카테고리 저장 상품 %s개 중 이미지 %s개 %s",
                code,
                len(stored),
                len(changed),
                "갱신 예정" if dry_run else "갱신",
            )
