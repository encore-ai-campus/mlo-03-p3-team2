import argparse

from sqlalchemy import bindparam, text
from sqlalchemy.exc import IntegrityError

from .categories import LOGGER
from .config import CrawlerError, Settings, load_settings
from .db import Database
from .media import open_image_client, open_storage, upload_image
from .storage import Product, classified

MAX_STOCK_QTY = 4_294_967_295


def initial_load_args(parser: argparse.ArgumentParser) -> argparse.Namespace:
    parser.add_argument("--local", action="store_true", help="로컬 초기 적재 대상 확인")
    parser.add_argument("--apply", action="store_true", help="초기 적재를 DB에 적용")
    parser.add_argument("--limit", type=int, help="초기 적재 최대 상품 수")
    parser.add_argument("--stock-qty", type=int, help="신규 상품당 초기 재고 (기본 0)")
    args = parser.parse_args()
    if not args.local and (
        args.apply or args.limit is not None or args.stock_qty is not None
    ):
        parser.error("--apply, --limit, --stock-qty는 --local과 함께 사용해 주세요.")
    if args.local and (
        args.images_only
        or args.copies is not None
        or getattr(args, "update_existing", False)
        or getattr(args, "continue_past_existing", False)
    ):
        parser.error(
            "--local은 --images-only, --copies, --update-existing, "
            "--continue-past-existing과 함께 사용할 수 없습니다."
        )
    if args.limit is not None and args.limit < 1:
        parser.error("--limit은 1 이상이어야 합니다.")
    if args.stock_qty is not None and not 0 <= args.stock_qty <= MAX_STOCK_QTY:
        parser.error(f"--stock-qty는 0~{MAX_STOCK_QTY} 사이여야 합니다.")
    return args


def import_initial_products(
    source: str, products: dict[str, list[Product]], args: argparse.Namespace
) -> None:
    items = classified(source, products)
    stock_qty = args.stock_qty or 0
    if not args.apply or args.dry_run:
        preview = items[: args.limit]
        for code, item in preview:
            LOGGER.info(
                "%s:%s | %s | %s | 정가 %s원 | 할인율 %s%% | 재고 %s",
                source,
                item.source_id,
                code,
                item.name,
                item.list_price,
                item.discount_rate,
                stock_qty,
            )
        LOGGER.info("초기 적재 후보 %s개. 저장하지 않았습니다.", len(preview))
    elif items:
        save_initial_products(load_settings(), source, items, args.limit, stock_qty)
    else:
        LOGGER.info("초기 적재 대상이 없습니다.")


def save_initial_products(
    settings: Settings,
    source: str,
    items: list[tuple[str, Product]],
    limit: int | None,
    stock_qty: int,
) -> int:
    database = Database(settings.for_initial_load())
    try:
        return _save_initial_products(
            database, settings, source, items, limit, stock_qty
        )
    finally:
        database.dispose()


def _save_initial_products(
    database: Database,
    settings: Settings,
    source: str,
    items: list[tuple[str, Product]],
    limit: int | None,
    stock_qty: int,
) -> int:
    candidates = {f"{source}:{item.source_id}": (code, item) for code, item in items}
    with database.connect() as conn:
        category_ids = dict(
            conn.execute(text("SELECT code, id FROM categories")).tuples().all()
        )
        existing = set(
            conn.execute(
                text(
                    "SELECT product_key FROM products WHERE product_key IN :keys"
                ).bindparams(bindparam("keys", expanding=True)),
                {"keys": list(candidates)},
            ).scalars()
        )
    pending = [key for key in candidates if key not in existing][:limit]
    if any(candidates[key][0] not in category_ids for key in pending):
        raise CrawlerError("초기 적재할 상품의 카테고리가 DB에 없습니다.")
    if not pending:
        LOGGER.info("초기 적재 0개, 기존 상품 %s개 제외", len(existing))
        return 0

    storage = open_storage(settings)
    rows = {}
    saved = []
    try:
        with open_image_client() as images:
            for key in pending:
                code, item = candidates[key]
                image = upload_image(
                    images, storage, source, item.source_id, item.image_url or ""
                )
                if image:
                    rows[key] = {
                        "product_key": key,
                        "name": item.name,
                        "list_price": item.list_price,
                        "discount_rate": item.discount_rate,
                        "category_id": category_ids[code],
                        "image_url": image,
                        "stock_qty": stock_qty,
                    }
        with database.connect() as conn, conn.begin():
            for key in sorted(rows):
                try:
                    result = conn.execute(
                        text("""
                        INSERT INTO products (product_key, name, list_price, discount_rate, category_id, image_url, stock_qty)
                        VALUES      (:product_key, :name, :list_price, :discount_rate, :category_id, :image_url, :stock_qty)
                        """),
                        rows[key],
                    )
                except IntegrityError as exc:
                    if exc.orig.args[:1] != (1062,):
                        raise
                    existing.add(key)
                else:
                    saved.append((key, result.lastrowid))
    except (CrawlerError, OSError):
        for row in rows.values():
            LOGGER.warning(
                "업로드된 이미지 객체 키 확인: %s",
                row["image_url"].removeprefix("/media/"),
            )
        raise

    for key, product_id in saved:
        LOGGER.info(
            "%s | %s | 상품 ID %s | /products/%s",
            key,
            candidates[key][0],
            product_id,
            product_id,
        )
    LOGGER.info(
        "초기 적재 %s개, 기존 상품 %s개 제외, 이미지 실패 %s개",
        len(saved),
        len(existing),
        len(pending) - len(rows),
    )
    return len(saved)
