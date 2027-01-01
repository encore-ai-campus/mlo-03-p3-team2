"""CJ더마켓 공개 카테고리의 일반 판매가를 라이브 상품으로 적재합니다."""

from __future__ import annotations

import argparse
import logging
import re
import sqlite3
import time
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from pydantic import ValidationError

from .categories import CATEGORY_CODES
from .config import CrawlerError, load_settings
from .image_update import update_images
from .initial_load import import_initial_products, initial_load_args
from .storage import Product, clean_image_url, parse_discount
from .user_api import import_products, resume_product_batches

if TYPE_CHECKING:
    from playwright.sync_api import Locator, Page

ORIGIN = "https://www.cjthemarket.com"
CATEGORY_PATH = "/the/product/category-product-list"
USER_AGENT = "EnshoraProductImporter"
CATEGORIES = CATEGORY_CODES["cjthemarket"]
CARDS = ".product__wrap--category .product__item[data-product-id]"
PAGE_BUTTON = ".btn__paging-no"
CARD_DATA = """cards => cards.map(card => [
    card.dataset.productId,
    card.querySelector(".product__name")?.textContent ?? "",
    card.querySelector(".product__price--info .discount__price--number")?.textContent ?? "",
    card.querySelector("img.thumbnail")?.src ?? "",
    card.querySelector(".product__price--info .original__price--number")?.textContent ?? "",
    card.querySelector(".product__price--info .discount__percent")?.textContent ?? "",
])"""
LOGGER = logging.getLogger(__name__)


def parse_card(
    source_id: str,
    name: str,
    sale_price: str,
    image_url: str = "",
    original: str = "",
    rate: str = "",
) -> Product | None:
    name = " ".join(name.split())
    sale_price = sale_price.strip()
    if not name or not re.fullmatch(r"[0-9]{1,20}", source_id):
        return None
    if not re.fullmatch(r"[0-9]{1,10}|[0-9]{1,3}(?:,[0-9]{3}){1,3}", sale_price):
        return None
    price = int(sale_price.replace(",", ""))
    if price > 2_147_483_647:
        return None
    original_price, discount_rate = parse_discount(price, original, rate)
    return Product(
        source_id,
        name[:160],
        price,
        clean_image_url(image_url),
        original_price,
        discount_rate,
    )


def move_to_page(page: Page, cards: Locator, number: int, delay: int) -> bool:
    button = page.locator(PAGE_BUTTON).and_(
        page.get_by_role("button", name=str(number), exact=True)
    )
    if not button.is_visible():
        button = page.locator(".btn__paging.next")
    if not button.is_visible() or not button.is_enabled():
        return False
    previous_id = cards.first.get_attribute("data-product-id")
    time.sleep(delay)
    button.click(timeout=15000)
    page.wait_for_function(
        """({selector, number, previous}) => {
            const active = document.querySelector(".btn__paging-no[aria-current=page]");
            const first = document.querySelector(selector);
            return active?.textContent.trim() === number &&
                first && first.dataset.productId !== previous;
        }""",
        arg={"selector": CARDS, "number": str(number), "previous": previous_id},
        timeout=15000,
    )
    return True


def collect_products(
    categories: list[str], pages: int, *, start_page: int = 1
) -> dict[str, list[Product]]:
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
                for number in range(1, start_page + pages):
                    if number > 1 and not move_to_page(page, cards, number, delay):
                        if number <= start_page:
                            raise ValueError(
                                f"CJ더마켓 {code} 카테고리에 시작 페이지 {start_page}가 없습니다."
                            )
                        break
                    if number < start_page:
                        continue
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
            except BrowserError as exc:
                raise ValueError(
                    f"CJ더마켓 카테고리 {code} 목록을 읽지 못했습니다."
                ) from exc
            result[code] = list(products.values())
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--category", action="append", choices=CATEGORIES)
    parser.add_argument(
        "--start-page", type=int, default=1, help="카테고리별 시작 페이지"
    )
    parser.add_argument(
        "--pages", type=int, default=1, help="카테고리별 최대 페이지 수"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="DB에 연결하지 않고 수집 결과 확인"
    )
    parser.add_argument(
        "--images-only",
        action="store_true",
        help="저장된 상품의 이미지 주소만 갱신",
    )
    parser.add_argument("--copies", type=int, help="수집 상품당 추가할 테스트 행 수")
    args = initial_load_args(parser)
    if args.copies is not None and args.copies < 1:
        parser.error("--copies는 1 이상이어야 합니다.")
    if args.pages < 1:
        parser.error("--pages는 1 이상이어야 합니다.")
    if args.start_page < 1:
        parser.error("--start-page는 1 이상이어야 합니다.")
    if args.images_only and args.copies is not None:
        parser.error("--images-only와 --copies는 함께 사용할 수 없습니다.")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        categories = list(dict.fromkeys(args.category or CATEGORIES))
        if args.local:
            products = collect_products(
                categories, args.pages, start_page=args.start_page
            )
            import_initial_products("cjthemarket", products, args)
            return 0
        if args.images_only:
            update_images(
                "cjthemarket",
                categories,
                lambda code, _: {
                    item.source_id: item.image_url
                    for item in collect_products(
                        [code], args.pages, start_page=args.start_page
                    )[code]
                    if item.image_url
                },
                dry_run=args.dry_run,
            )
            return 0

        settings = load_settings() if not args.dry_run and args.copies is None else None
        resumed = resume_product_batches(settings, "cjthemarket") if settings else 0
        products = collect_products(categories, args.pages, start_page=args.start_page)
        count = import_products(
            "cjthemarket",
            products,
            dry_run=args.dry_run,
            copies=args.copies,
            settings=settings,
        )
        if not args.dry_run:
            LOGGER.info("상품 %s개 적재 완료", resumed + count)
    except ValidationError:
        LOGGER.error("크롤러 접속 설정을 확인해 주세요.")
        return 1
    except (CrawlerError, OSError, ValueError, sqlite3.Error) as exc:
        LOGGER.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
