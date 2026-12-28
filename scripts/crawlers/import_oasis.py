"""오아시스마켓 상품을 신상품순으로 읽어 라이브 상품으로 적재합니다."""

from __future__ import annotations

import argparse
import logging
import re
import sqlite3
import time
from typing import TYPE_CHECKING
from urllib.robotparser import RobotFileParser

import httpx
from pydantic import ValidationError

from .config import CrawlerError, load_settings
from .db import Database
from .image_update import update_images
from .storage import Product, clean_image_url, save_products
from .user_api import resume_product_batches, save_product_batches

if TYPE_CHECKING:
    from playwright.sync_api import Page

ORIGIN = "https://www.oasis.co.kr"
LIST_URL = f"{ORIGIN}/product/list"
USER_AGENT = "EnshoraProductImporter"
CATEGORY_KEYS = {
    "2": "OASIS_2_FARM",
    "3": "OASIS_3_MEAT",
    "4": "OASIS_4_SEAFOOD",
    "1184": "OASIS_1184_DAIRY",
    "118": "OASIS_118_BAKERY",
    "53": "OASIS_53_HMR",
    "44": "OASIS_44_SIDE_DISH",
    "6": "OASIS_6_SEASONING_NOODLE",
    "7": "OASIS_7_HEALTH_DRINK",
}
IMAGE_URL = "https://oasisprodproduct.edge.naverncp.com/{source_id}/thumb/300"
LOGGER = logging.getLogger(__name__)
SALE_AMOUNT = re.compile(r"[0-9]{1,10}|[0-9]{1,3}(?:,[0-9]{3}){1,3}")
READ_LIST = """html => {
    const doc = new DOMParser().parseFromString(html, "text/html");
    const list = doc.querySelector(".listProductNew");
    if (!list) return null;
    return {
        pages: list.querySelector('input[name="totalPages"]')?.value,
        current: doc.querySelector(".pagingWrap .on")?.textContent.trim(),
        cards: [...list.querySelectorAll("li.pListItem[data-productid]")].map(card => {
            const price = card.querySelector(".info_price .price_discount b")?.textContent;
            return [card.dataset.productid,
                card.querySelector(".info_title .listTit")?.textContent ?? "", price ?? "",
                card.querySelector("img.swiper-lazy")?.dataset.src ?? ""];
        }),
    };
}"""


def parse_card(
    source_id: str, name: str, amount: str, image_url: str = ""
) -> Product | None:
    name = " ".join(name.split())
    amount = amount.strip().removesuffix("원").strip()
    if not name or not re.fullmatch(r"[0-9]{1,20}", source_id):
        return None
    if not SALE_AMOUNT.fullmatch(amount):
        return None
    price = int(amount.replace(",", ""))
    if price > 2_147_483_647:
        return None
    # 목록의 원본 크기(999) 대신 300px 이미지를 사용합니다.
    image_url = re.sub(r"/thumb/999$", "/thumb/300", image_url.strip())
    return Product(source_id, name[:160], price, clean_image_url(image_url))


def read_category(
    client: httpx.Client,
    page: Page,
    robots: RobotFileParser,
    code: str,
    start_page: int,
    pages: int,
) -> list[Product]:
    products: dict[str, Product] = {}
    previous_ids: list[str] = []
    for number in range(start_page, start_page + pages):
        request = client.build_request(
            "GET",
            LIST_URL,
            params={
                "categoryId": code,
                "page": number,
                "sort": "launchingDt",
                "direction": "desc",
                "rows": 60,
            },
        )
        if not robots.can_fetch(USER_AGENT, str(request.url)):
            raise ValueError(
                f"robots.txt에서 오아시스 카테고리 {code} 접근을 제한합니다."
            )
        time.sleep(max(1, int(robots.crawl_delay(USER_AGENT) or 0)))
        response = client.send(request)
        response.raise_for_status()
        data = page.evaluate(READ_LIST, response.text)
        if data is None:
            raise ValueError(f"오아시스 {code} 카테고리의 상품 목록을 찾지 못했습니다.")
        cards = data["cards"]
        if not cards:
            break
        current = data.get("current")
        ids = [row[0] for row in cards]
        if (current is not None and current != str(number)) or ids == previous_ids:
            raise ValueError(
                f"오아시스 {code} 카테고리 {number}페이지를 확인하지 못했습니다."
            )
        previous_ids = ids
        parsed = []
        for card in cards:
            if (product := parse_card(*card)) is not None:
                parsed.append(product)
        if not parsed:
            raise ValueError(
                f"오아시스 {code} 카테고리 {number}페이지에 유효한 판매가가 없습니다."
            )
        for product in parsed:
            products.setdefault(product.source_id, product)
        LOGGER.info(
            "%s 카테고리 %s페이지 상품 %s개, 제외 %s개",
            code,
            number,
            len(parsed),
            len(cards) - len(parsed),
        )
        total_pages = data.get("pages") or ""
        if total_pages.isdecimal() and number >= int(total_pages):
            break
    return list(products.values())


def collect_products(
    categories: list[str], start_page: int, pages: int
) -> dict[str, list[Product]]:
    try:
        from playwright.sync_api import Error as BrowserError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ValueError("Playwright와 Chrome을 설치해 주세요.") from exc
    with httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT}) as client:
        response = client.get(f"{ORIGIN}/robots.txt")
        robots = RobotFileParser()
        if response.status_code in (404, 410):
            robots.parse([])
        else:
            response.raise_for_status()
            robots.parse(response.text.splitlines())
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="chrome", timeout=20000)
                page = browser.new_page()
                return {
                    code: read_category(client, page, robots, code, start_page, pages)
                    for code in categories
                }
        except BrowserError as exc:
            raise ValueError(
                "Chrome에서 오아시스 상품 HTML을 읽지 못했습니다."
            ) from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--category", action="append", choices=CATEGORY_KEYS)
    parser.add_argument(
        "--start-page", type=int, default=1, help="카테고리별 시작 페이지"
    )
    parser.add_argument(
        "--pages", type=int, default=1, help="카테고리별 최대 페이지 수"
    )
    parser.add_argument(
        "--images-only",
        action="store_true",
        help="저장된 상품의 이미지 주소만 갱신",
    )
    parser.add_argument("--copies", type=int, help="수집 상품당 추가할 테스트 행 수")
    parser.add_argument(
        "--dry-run", action="store_true", help="DB 연결 없이 수집 결과 확인"
    )
    args = parser.parse_args()
    for name in ("start_page", "pages", "copies"):
        value = getattr(args, name)
        if value is not None and value < 1:
            parser.error(f"--{name.replace('_', '-')}는 1 이상이어야 합니다.")
    if args.images_only and args.copies is not None:
        parser.error("--images-only와 --copies는 함께 사용할 수 없습니다.")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        categories = list(dict.fromkeys(args.category or CATEGORY_KEYS))
        if args.images_only:
            # 이미지 주소가 상품번호로 정해지므로 목록을 다시 읽지 않습니다.
            update_images(
                "oasis",
                categories,
                lambda _, source_ids: {
                    source_id: IMAGE_URL.format(source_id=source_id)
                    for source_id in source_ids
                },
                category_keys={code: CATEGORY_KEYS[code] for code in categories},
                dry_run=args.dry_run,
            )
            return 0
        resumed = 0
        if not args.dry_run and args.copies is None:
            resumed = resume_product_batches(load_settings(), "oasis")
        products = collect_products(categories, args.start_page, args.pages)
        count = sum(map(len, products.values()))
        if args.dry_run:
            for code, items in products.items():
                for product in items[:2]:
                    LOGGER.info("%s | %s | %s원", code, product.name, product.price)
            LOGGER.info(
                "상품 %s개 × %s = %s개 적재 예정",
                count,
                args.copies or 1,
                count * (args.copies or 1),
            )
            return 0
        settings = load_settings()
        if args.copies is None:
            count = resumed + save_product_batches(
                settings, "oasis", products, CATEGORY_KEYS
            )
        elif count:
            database = Database(settings.for_test_copies())
            try:
                with database.connect() as connection, connection.begin():
                    count = save_products(
                        connection,
                        products,
                        copies=args.copies,
                        category_keys=CATEGORY_KEYS,
                        source="oasis",
                    )
            finally:
                database.dispose()
        LOGGER.info("상품 %s개 적재 완료", count)
    except ValidationError:
        LOGGER.error("크롤러 접속 설정을 확인해 주세요.")
        return 1
    except (CrawlerError, OSError, ValueError, httpx.HTTPError, sqlite3.Error) as exc:
        LOGGER.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
