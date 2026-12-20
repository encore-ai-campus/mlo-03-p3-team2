"""CJ더마켓 공개 카테고리의 일반 판매가를 라이브 상품으로 적재합니다."""

from __future__ import annotations

import argparse
import logging
import re
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.errors import AppError
from app.db.connection import Database
from app.live.product_images import IMAGE_ROUTE, find_broadcast_image
from app.live.product_import_copies import save_test_copies

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy import Connection

ORIGIN = "https://www.cjthemarket.com"
CATEGORY_PATH = "/the/product/category-product-list"
USER_AGENT = "EnshoraProductImporter"
BROADCAST_IDS = dict(
    zip(
        (
            "0036",
            "0040",
            "0057",
            "0038",
            "0041",
            "0043",
            "0042",
            "0044",
            "0048",
            "0049",
            "0045",
            "0047",
            "0061",
            "0006",
            "0062",
        ),
        range(17, 32),
        strict=True,
    )
)
CARDS = ".product__wrap--category .product__item[data-product-id]"
PAGE_BUTTON = ".btn__paging-no"
CARD_DATA = """cards => cards.map(card => [
    card.dataset.productId,
    card.querySelector(".product__name")?.textContent ?? "",
    card.querySelector(".product__price--info .discount__price--number")?.textContent ?? "",
])"""
LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Product:
    source_id: str
    name: str
    price: int


def parse_card(source_id: str, name: str, sale_price: str) -> Product | None:
    name = " ".join(name.split())
    sale_price = sale_price.strip()
    if not name or not re.fullmatch(r"[0-9]{1,20}", source_id):
        return None
    if not re.fullmatch(r"[0-9]{1,10}|[0-9]{1,3}(?:,[0-9]{3}){1,3}", sale_price):
        return None
    price = int(sale_price.replace(",", ""))
    if price > 2_147_483_647:
        return None
    return Product(source_id, name[:160], price)


def collect_products(categories: list[str], pages: int) -> dict[str, list[Product]]:
    try:
        from playwright.sync_api import Error as BrowserError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ValueError("Playwright와 Chrome을 설치해 주세요.") from exc

    robots = RobotFileParser()
    with urlopen(
        Request(f"{ORIGIN}/robots.txt", headers={"User-Agent": USER_AGENT}), timeout=15
    ) as response:
        robots.parse(response.read().decode("utf-8-sig").splitlines())
    delay = max(1, int(robots.crawl_delay(USER_AGENT) or 0))
    result = {}
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome", timeout=20000)
        except BrowserError as exc:
            raise ValueError("Chrome을 실행할 수 없습니다.") from exc
        page = browser.new_page(locale="ko-KR")
        for code in categories:
            url = f"{ORIGIN}{CATEGORY_PATH}?ctgrId={code}"
            if not robots.can_fetch(USER_AGENT, url):
                raise ValueError(
                    f"robots.txt에서 CJ더마켓 카테고리 {code} 접근을 제한합니다."
                )
            products: dict[str, Product] = {}
            try:
                time.sleep(delay)
                response = page.goto(url, wait_until="domcontentloaded", timeout=20000)
                location = urlsplit(page.url)
                if (
                    response is None
                    or not response.ok
                    or location.netloc != urlsplit(ORIGIN).netloc
                    or location.path != CATEGORY_PATH
                    or parse_qs(location.query).get("ctgrId") != [code]
                ):
                    raise ValueError(f"CJ더마켓 카테고리 {code}에 접근하지 못했습니다.")
                cards = page.locator(CARDS).filter(visible=True)
                cards.first.wait_for(timeout=15000)
                for number in range(1, pages + 1):
                    records = cards.evaluate_all(CARD_DATA)
                    parsed = [
                        product for row in records if (product := parse_card(*row))
                    ]
                    if not parsed:
                        raise ValueError(
                            f"{code} 카테고리 {number}페이지에 일반 판매가가 없습니다."
                        )
                    products.update((product.source_id, product) for product in parsed)
                    LOGGER.info(
                        "%s 카테고리 %s페이지 상품 %s개, 제외 %s개",
                        code,
                        number,
                        len(parsed),
                        len(records) - len(parsed),
                    )
                    if number == pages:
                        break
                    next_page = page.locator(PAGE_BUTTON).and_(
                        page.get_by_role("button", name=str(number + 1), exact=True)
                    )
                    if not next_page.is_visible():
                        break
                    time.sleep(delay)
                    next_page.click(timeout=15000)
                    page.wait_for_function(
                        """({selector, number, previous}) => {
                            const active = document.querySelector(".btn__paging-no[aria-current=page]");
                            const first = document.querySelector(selector);
                            return active?.textContent.trim() === number &&
                                first && first.dataset.productId !== previous;
                        }""",
                        arg={
                            "selector": CARDS,
                            "number": str(number + 1),
                            "previous": records[0][0],
                        },
                        timeout=15000,
                    )
            except BrowserError as exc:
                raise ValueError(
                    f"CJ더마켓 카테고리 {code} 목록을 읽지 못했습니다."
                ) from exc
            result[code] = list(products.values())
    return result


def save_products(
    connection: Connection,
    categories: dict[str, list[Product]],
    image_dir: Path,
    *,
    copies: int | None = None,
) -> int:
    rows: list[dict[str, str | int]] = []
    for code, products in categories.items():
        if not products:
            continue
        broadcast_id = BROADCAST_IDS[code]
        broadcast_key = connection.execute(
            text("SELECT broadcast_key FROM live_broadcasts WHERE id = :id FOR UPDATE"),
            {"id": broadcast_id},
        ).scalar_one_or_none()
        if not broadcast_key:
            raise ValueError(
                f"live_broadcasts에서 방송 ID {broadcast_id}를 찾지 못했습니다."
            )
        find_broadcast_image(image_dir, broadcast_id)
        image_url = "/api/products" + IMAGE_ROUTE.format(broadcast_id=broadcast_id)
        rows.extend(
            {
                "product_key": f"cjthemarket:{broadcast_id}:{product.source_id}",
                "broadcast_id": broadcast_id,
                "broadcast_key": broadcast_key,
                "name": product.name,
                "price": product.price,
                "image_url": image_url,
            }
            for product in products
        )
    if copies is not None and rows:
        run_id = save_test_copies(connection, rows, copies)
        LOGGER.info("테스트 실행 ID %s", run_id)
        return len(rows) * copies
    if rows:
        connection.execute(
            text(
                """
                INSERT INTO live_products
                    (product_key, broadcast_id, broadcast_key, name, price, image_url)
                VALUES (:product_key, :broadcast_id, :broadcast_key, :name, :price, :image_url)
                ON DUPLICATE KEY UPDATE
                    broadcast_key = VALUES(broadcast_key),
                    name = VALUES(name),
                    price = VALUES(price),
                    image_url = VALUES(image_url),
                    updated_at = CURRENT_TIMESTAMP
                """
            ),
            rows,
        )
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--category", action="append", choices=BROADCAST_IDS)
    parser.add_argument(
        "--pages", type=int, default=1, help="카테고리별 최대 페이지 수"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="DB에 연결하지 않고 수집 결과 확인"
    )
    parser.add_argument("--copies", type=int, help="수집 상품당 추가할 테스트 행 수")
    args = parser.parse_args()
    if args.copies is not None and args.copies < 1:
        parser.error("--copies는 1 이상이어야 합니다.")
    if args.pages < 1:
        parser.error("--pages는 1 이상이어야 합니다.")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        categories = list(dict.fromkeys(args.category or BROADCAST_IDS))
        products = collect_products(categories, args.pages)
        if args.dry_run:
            if args.copies is not None:
                count = sum(map(len, products.values()))
                LOGGER.info(
                    "상품 %s개 × %s = 테스트 행 %s개 적재 예정",
                    count,
                    args.copies,
                    count * args.copies,
                )
            for code, items in products.items():
                for product in items[:2]:
                    LOGGER.info(
                        "%s | 방송 %s | %s | %s원",
                        code,
                        BROADCAST_IDS[code],
                        product.name,
                        product.price,
                    )
            return 0

        settings = Settings()
        if settings.live_product_image_dir is None:
            raise ValueError("LIVE_PRODUCT_IMAGE_DIR에 이미지 폴더를 설정해 주세요.")
        database = Database(settings)
        try:
            with database.get_engine().begin() as connection:
                count = save_products(
                    connection,
                    products,
                    settings.live_product_image_dir,
                    copies=args.copies,
                )
        finally:
            database.dispose()
        LOGGER.info("상품 %s개 적재 완료", count)
    except (AppError, SQLAlchemyError, ValidationError):
        LOGGER.error("DB 적재 실패. DB 연결 설정과 테이블 스키마를 확인해 주세요.")
        return 1
    except (OSError, ValueError) as exc:
        LOGGER.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
