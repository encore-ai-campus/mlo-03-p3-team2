"""컬리 카테고리의 표시 판매가를 방송 상품으로 적재합니다."""

from __future__ import annotations

import argparse
import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from pydantic import ValidationError
from sqlalchemy import Connection, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.errors import AppError
from app.db.connection import Database
from app.live.product_images import IMAGE_ROUTE, find_broadcast_image
from app.live.product_import_copies import save_test_copies

if TYPE_CHECKING:
    from playwright.sync_api import Page

CATEGORY_URL = "https://www.kurly.com/categories/"
ROBOTS_URL = "https://www.kurly.com/robots.txt"
USER_AGENT = "EnshoraProductImporter"
CATEGORY_KEYS = {
    "907": "KURLY_907_VEGETABLE",
    "908": "KURLY_908_FRUIT_GRAIN",
    "909": "KURLY_909_SEAFOOD",
    "910": "KURLY_910_MEAT_EGG",
    "911": "KURLY_911_SOUP_SIDE",
    "912": "KURLY_912_MEALKIT_SALAD",
    "913": "KURLY_913_NOODLE_OIL",
    "914": "KURLY_914_WATER_DRINK",
    "383": "KURLY_383_COFFEE_TEA",
    "249": "KURLY_249_SNACK_RICE_CAKE",
    "915": "KURLY_915_BAKERY",
    "018": "KURLY_018_DAIRY",
    "032": "KURLY_032_HEALTH_FOOD",
    "722": "KURLY_722_WINE_WHISKY",
    "251": "KURLY_251_TRADITIONAL_LIQUOR",
    "919008": "KURLY_919008_BABY_FOOD_INGR",
}
CARD_SELECTOR = 'a[href^="/goods/"]:has(h4)'
PRODUCT_PATH = re.compile(r"/goods/([0-9]{1,20})/?")
SALE_PRICE = re.compile(r"([0-9]{1,10}|[0-9]{1,3}(?:,[0-9]{3}){1,3})\s*원\s*~?")
LOGGER = logging.getLogger(__name__)

CARD_DATA = """cards => cards.map(card => {
    const prices = [...card.querySelectorAll("span")].filter(span => {
        if (span.children.length || !span.getClientRects().length ||
            !/^[0-9,]+\\s*원\\s*~?$/.test(span.innerText.trim())) return false;
        for (let node = span; node !== card; node = node.parentElement) {
            if (node.matches("s, del, strike") ||
                getComputedStyle(node).textDecorationLine.includes("line-through")) return false;
        }
        return true;
    });
    return {
        path: card.pathname || new URL(card.getAttribute("href"), location.href).pathname,
        name: card.querySelector("h4").innerText,
        prices: [...new Set(prices.map(span => span.innerText.trim()))],
    };
})"""


@dataclass(frozen=True)
class Product:
    source_id: str
    name: str
    price: int


def parse_card(path: str, name: str, prices: list[str]) -> Product | None:
    product_id = PRODUCT_PATH.fullmatch(path)
    name = " ".join(name.split())
    if product_id is None or not name:
        return None
    amounts = []
    for candidate in prices:
        match = SALE_PRICE.fullmatch(candidate)
        if match is not None:
            amount = int(match[1].replace(",", ""))
            if amount <= 2_147_483_647:
                amounts.append(amount)
    if not amounts:
        return None
    return Product(product_id[1], name[:160], min(amounts))


def read_robots() -> RobotFileParser:
    robots = RobotFileParser()
    with urlopen(
        Request(ROBOTS_URL, headers={"User-Agent": USER_AGENT}), timeout=15
    ) as response:
        robots.parse(response.read().decode("utf-8-sig").splitlines())
    return robots


def read_category_page(
    page: Page,
    robots: RobotFileParser,
    code: str,
    page_number: int,
    existing_ids: set[str],
    *,
    continue_past_existing: bool = False,
) -> tuple[list[Product], bool]:
    url = f"{CATEGORY_URL}{code}?page={page_number}&per_page=96&sorted_type=0"
    if not robots.can_fetch(USER_AGENT, url):
        raise ValueError(f"robots.txt에서 카테고리 {code} 접근을 허용하지 않습니다.")
    time.sleep(max(1, int(robots.crawl_delay(USER_AGENT) or 0)))
    response = page.goto(url, wait_until="domcontentloaded", timeout=20000)
    if (
        response is None
        or not response.ok
        or urlsplit(page.url).path != f"/categories/{code}"
    ):
        raise ValueError(
            f"카테고리 {code}의 {page_number}페이지에 접근하지 못했습니다."
        )
    cards = page.locator(CARD_SELECTOR).filter(visible=True)
    empty = page.get_by_text("등록된 상품이 없습니다.", exact=True).filter(visible=True)
    cards.first.or_(empty).first.wait_for(timeout=15000)
    if cards.count() == 0:
        LOGGER.info(
            "카테고리 %s의 %s페이지에 상품이 없어 종료합니다.", code, page_number
        )
        return [], True

    records = cards.evaluate_all(CARD_DATA)
    products: list[Product] = []
    found_existing = False
    for record in records:
        match = PRODUCT_PATH.fullmatch(record["path"])
        if match is not None and match[1] in existing_ids:
            found_existing = True
            if continue_past_existing:
                continue
            LOGGER.info(
                "카테고리 %s의 %s페이지에서 기존 상품 %s를 만나 종료합니다. 신규 %s건",
                code,
                page_number,
                match[1],
                len(products),
            )
            return products, True
        product = parse_card(record["path"], record["name"], record["prices"])
        if product is not None:
            products.append(product)
    if not products and not found_existing:
        raise ValueError(
            f"카테고리 {code}의 {page_number}페이지에서 판매가를 찾지 못했습니다."
        )
    LOGGER.info(
        "%s 카테고리 %s페이지 상품 %s건, 제외 %s건",
        code,
        page_number,
        len(products),
        len(records) - len(products),
    )
    return products, False


def collect_products(
    categories: list[str],
    page_count: int,
    existing_by_category: dict[str, set[str]] | None = None,
    *,
    start_page: int = 1,
    continue_past_existing: bool = False,
) -> dict[str, list[Product]]:
    try:
        from playwright.sync_api import Error as BrowserError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ValueError("수집 명령에 필요한 Playwright를 설치하세요.") from exc
    robots = read_robots()
    existing_by_category = existing_by_category or {}
    categories_products = {}
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome", timeout=20000)
        except BrowserError as exc:
            raise ValueError(
                "Chrome을 실행하지 못했습니다. 설치 상태를 확인하세요."
            ) from exc
        page = browser.new_page(locale="ko-KR")
        for code in categories:
            products: dict[str, Product] = {}
            existing_ids = existing_by_category.get(code, set())
            for number in range(start_page, start_page + page_count):
                previous_count = len(products)
                try:
                    page_products, stop_category = read_category_page(
                        page,
                        robots,
                        code,
                        number,
                        existing_ids,
                        continue_past_existing=continue_past_existing,
                    )
                except BrowserError as exc:
                    raise ValueError(
                        f"카테고리 {code}의 {number}페이지에서 상품을 읽지 못했습니다."
                    ) from exc
                for product in page_products:
                    products.setdefault(product.source_id, product)
                if stop_category:
                    break
                if not continue_past_existing and len(products) == previous_count:
                    LOGGER.info(
                        "카테고리 %s의 %s페이지에 새 상품이 없어 종료합니다.",
                        code,
                        number,
                    )
                    break
            categories_products[code] = list(products.values())
    return categories_products


def load_existing_product_ids(
    connection: Connection, categories: list[str]
) -> dict[str, set[str]]:
    existing_by_category = {}
    for code in categories:
        broadcast_key = CATEGORY_KEYS[code]
        broadcast_id = connection.execute(
            text("SELECT id FROM live_broadcasts WHERE broadcast_key = :key"),
            {"key": broadcast_key},
        ).scalar_one_or_none()
        if broadcast_id is None:
            raise ValueError(f"방송 키 {broadcast_key}를 찾지 못했습니다.")
        prefix = f"kurly:{broadcast_id}:"
        keys = connection.execute(
            text(
                "SELECT product_key FROM live_products "
                "WHERE broadcast_id = :broadcast_id AND product_key LIKE :pattern"
            ),
            {"broadcast_id": broadcast_id, "pattern": f"{prefix}%"},
        ).scalars()
        existing_by_category[code] = {key.removeprefix(prefix) for key in keys}
    return existing_by_category


def save_products(
    connection: Connection,
    products: dict[str, list[Product]],
    image_dir: Path,
    *,
    copies: int | None = None,
    category_keys: dict[str, str] | None = None,
    source: str = "kurly",
) -> None:
    rows: list[dict[str, str | int]] = []
    for code, category_products in products.items():
        if not category_products:
            continue
        broadcast_key = (CATEGORY_KEYS if category_keys is None else category_keys)[
            code
        ]
        broadcast_id = connection.execute(
            text(
                "SELECT id FROM live_broadcasts WHERE broadcast_key = :key FOR UPDATE"
            ),
            {"key": broadcast_key},
        ).scalar_one_or_none()
        if broadcast_id is None:
            raise ValueError(f"방송 키 {broadcast_key}를 찾지 못했습니다.")
        find_broadcast_image(image_dir, broadcast_id)
        image_url = "/api/products" + IMAGE_ROUTE.format(broadcast_id=broadcast_id)
        for product in category_products:
            rows.append(
                {
                    "product_key": f"{source}:{broadcast_id}:{product.source_id}",
                    "broadcast_id": broadcast_id,
                    "broadcast_key": broadcast_key,
                    "name": product.name,
                    "price": product.price,
                    "image_url": image_url,
                }
            )
    if not rows:
        return
    if copies is not None and rows:
        run_id = save_test_copies(connection, rows, copies)
        LOGGER.info("테스트 실행 ID %s", run_id)
        return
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--category", action="append", choices=CATEGORY_KEYS)
    parser.add_argument(
        "--start-page", type=int, default=1, help="수집을 시작할 페이지"
    )
    parser.add_argument(
        "--pages", type=int, default=1, help="시작 페이지부터 읽을 최대 페이지 수"
    )
    parser.add_argument(
        "--continue-past-existing",
        action="store_true",
        help="기존 상품을 건너뛰고 지정한 페이지까지 계속 수집",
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
    if args.start_page < 1:
        parser.error("--start-page는 1 이상이어야 합니다.")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        requested = args.category or CATEGORY_KEYS
        categories = [code for code in CATEGORY_KEYS if code in requested]
        if args.dry_run:
            products = collect_products(
                categories,
                args.pages,
                start_page=args.start_page,
                continue_past_existing=args.continue_past_existing,
            )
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
                    LOGGER.info("%s | %s | %s원", code, product.name, product.price)
        else:
            settings = Settings()
            if settings.live_product_image_dir is None:
                raise ValueError("LIVE_PRODUCT_IMAGE_DIR에 이미지 폴더를 설정하세요.")
            database = Database(settings)
            try:
                engine = database.get_engine()
                existing_by_category = {}
                if args.copies is None:
                    with engine.connect() as connection:
                        existing_by_category = load_existing_product_ids(
                            connection, categories
                        )
                products = collect_products(
                    categories,
                    args.pages,
                    existing_by_category,
                    start_page=args.start_page,
                    continue_past_existing=args.continue_past_existing,
                )
                if any(products.values()):
                    with engine.begin() as connection:
                        save_products(
                            connection,
                            products,
                            settings.live_product_image_dir,
                            copies=args.copies,
                        )
            finally:
                database.dispose()
            LOGGER.info(
                "상품 %s건 적재 완료",
                sum(map(len, products.values())) * (args.copies or 1),
            )
    except (AppError, SQLAlchemyError, ValidationError):
        LOGGER.error("DB 적재 실패. 접속 설정과 확장 스키마를 확인하세요.")
        return 1
    except (OSError, ValueError) as exc:
        LOGGER.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
