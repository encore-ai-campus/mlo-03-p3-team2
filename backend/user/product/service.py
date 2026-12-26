from time import perf_counter

from app.core.config import ProductDbLayout
from app.core.errors import AppError
from app.db.connection import Database
from user.product.elasticsearch_repository import ElasticsearchProductRepository
from user.product.fanout_repository import count_fanout_rows
from user.product.product_events import ProductEventPublisher
from user.product.repository import (
    BroadcastRepository,
    DuplicateProductError,
    ProductRepository,
)
from user.product.schemas import (
    BroadcastSearchPage,
    FanoutResponse,
    ProductCreate,
    ProductDetail,
    ProductDetailResponse,
    ProductEvent,
    ProductPage,
    ProductSearchComparison,
    ProductSearchComparisonItem,
    ProductSearchPage,
    ProductUpdate,
)


class ProductSearchService:
    def __init__(self, repository: ProductRepository) -> None:
        self.repository = repository

    def search(self, keyword: str, after_id: int, limit: int) -> ProductSearchPage:
        matches = self.repository.search_by_name(keyword, after_id, limit + 1)
        items = matches[:limit]
        return ProductSearchPage(
            items=items,
            next_after_id=items[-1].id if len(matches) > limit else None,
            total_count=self.repository.count_by_name(keyword),
        )


class ProductCatalogService:
    def __init__(self, repository: ProductRepository) -> None:
        self.repository = repository

    def list_products(self, after_id: int, limit: int) -> ProductPage:
        products = self.repository.list_after_id(after_id, limit + 1)
        items = products[:limit]
        return ProductPage(
            items=items,
            next_after_id=items[-1].id if len(products) > limit else None,
        )

    def get_product(self, product_id: int) -> ProductDetailResponse:
        product = self.repository.find_by_id(product_id)
        if product is None:
            raise AppError(404, "PRODUCT_NOT_FOUND", "상품을 찾을 수 없습니다.")
        related = self.repository.list_related(product.broadcast_id, product.id)
        return ProductDetailResponse(**product.model_dump(), related_products=related)


class ProductManagementService:
    def __init__(
        self,
        products: ProductRepository,
        broadcasts: BroadcastRepository,
        publisher: ProductEventPublisher,
    ) -> None:
        self.products = products
        self.broadcasts = broadcasts
        self.publisher = publisher

    def create(self, payload: ProductCreate) -> ProductDetail:
        broadcast_key = self.broadcasts.find_key_by_id(payload.broadcast_id)
        if broadcast_key is None:
            raise AppError(404, "BROADCAST_NOT_FOUND", "방송을 찾을 수 없습니다.")
        try:
            product_id = self.products.create(payload, broadcast_key)
        except DuplicateProductError as exc:
            raise AppError(
                409, "PRODUCT_ALREADY_EXISTS", "이미 사용 중인 상품 키입니다."
            ) from exc
        product = self._get(product_id)
        self.products.commit()
        # 커밋과 발행 사이에 서버가 종료되면 이벤트가 유실됩니다.
        self.publisher.publish(ProductEvent(op="c", after=product))
        return product

    def update(self, product_id: int, payload: ProductUpdate) -> ProductDetail:
        self.products.update(product_id, payload)
        product = self._get(product_id)
        self.products.commit()
        self.publisher.publish(ProductEvent(op="u", after=product))
        return product

    def _get(self, product_id: int) -> ProductDetail:
        product = self.products.find_by_id(product_id)
        if product is None:
            raise AppError(404, "PRODUCT_NOT_FOUND", "상품을 찾을 수 없습니다.")
        return product


class BroadcastSearchService:
    def __init__(self, repository: BroadcastRepository) -> None:
        self.repository = repository

    def search(self, keyword: str, after_id: int, limit: int) -> BroadcastSearchPage:
        matches = self.repository.search_by_title(keyword, after_id, limit + 1)
        items = matches[:limit]
        return BroadcastSearchPage(
            items=items,
            next_after_id=items[-1].id if len(matches) > limit else None,
        )


def get_fanout(database: Database, product_id: int) -> FanoutResponse:
    with database.connect() as connection:
        row_count = count_fanout_rows(connection, product_id)
    if row_count == 0:
        raise AppError(404, "PRODUCT_NOT_FOUND", "상품 상세 조회 결과가 없습니다.")
    return FanoutResponse(product_id=product_id, row_count=row_count)


def compare_mariadb_search(
    database: Database, keyword: str, size: int, layout: ProductDbLayout = "legacy"
) -> ProductSearchComparison:
    start = perf_counter()
    with database.connect() as connection:
        items = ProductRepository(connection, layout).search_by_keywords(keyword, size)
    results = [
        ProductSearchComparisonItem.model_validate(item, from_attributes=True)
        for item in items
    ]
    return ProductSearchComparison(
        database="MariaDB",
        search_type="LIKE",
        keyword=keyword,
        elapsed_ms=round((perf_counter() - start) * 1000, 3),
        count=len(results),
        results=results,
    )


def compare_elasticsearch_search(
    repository: ElasticsearchProductRepository, keyword: str, size: int
) -> ProductSearchComparison:
    start = perf_counter()
    results = repository.search_by_keywords(keyword, size)
    return ProductSearchComparison(
        database="Elasticsearch",
        search_type="MATCH",
        keyword=keyword,
        elapsed_ms=round((perf_counter() - start) * 1000, 3),
        count=len(results),
        results=results,
    )
