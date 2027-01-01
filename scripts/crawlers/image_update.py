"""이미 저장된 수집 상품의 이미지를 갱신합니다."""

import logging
from collections.abc import Callable
from itertools import islice

from .categories import category_options
from .config import CrawlerError, load_settings
from .media import open_image_client, open_storage, upload_image
from .user_api import BATCH_SIZE, open_api, request, stored_products

LOGGER = logging.getLogger(__name__)
ImageReader = Callable[[str, set[str]], dict[str, str]]


def update_images(
    source: str,
    categories: list[str],
    read_images: ImageReader,
    *,
    dry_run: bool = False,
) -> None:
    settings = load_settings()
    with open_api(settings.user_api_base_url) as user:
        stored = stored_products(user, source)
        candidates = {}
        for code in categories:
            options = category_options(source, code)
            ids = {
                row["source_id"] for row in stored if row["category_code"] in options
            }
            if ids:
                candidates.update(
                    (key, url)
                    for key, url in read_images(code, ids).items()
                    if key in ids
                )
        if dry_run or not candidates:
            LOGGER.info("이미지 갱신 대상 %s개", len(candidates))
            return

        storage = open_storage(settings)
        saved_paths = {row["source_id"]: row["image_url"] for row in stored}
        with open_image_client() as images:
            updates = (
                {"source_id": source_id, "image_url": path}
                for source_id, url in candidates.items()
                if (path := upload_image(images, storage, source, source_id, url))
                and path != saved_paths[source_id]
            )
            updated = 0
            while batch := list(islice(updates, BATCH_SIZE)):
                result = request(
                    user,
                    "PATCH",
                    "/api/internal/crawler-product-images",
                    json={"source": source, "items": batch},
                )
                if result["matched_count"] != len(batch):
                    raise CrawlerError("일부 상품 이미지를 갱신하지 못했습니다.")
                updated += len(batch)
        LOGGER.info("이미지 %s개 갱신", updated)
