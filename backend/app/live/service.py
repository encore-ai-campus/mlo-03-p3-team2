from time import perf_counter

from app.db.connection import Database
from app.live.elasticsearch_repository import ElasticsearchProductRepository
from app.live.repository import BroadcastRepository, ProductRepository
from app.live.schemas import (
    BroadcastSearchPage,
    ProductPage,
    ProductSearchComparison,
    ProductSearchComparisonItem,
    ProductSearchPage,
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


def compare_mariadb_search(
    database: Database, keyword: str, size: int
) -> ProductSearchComparison:
    start = perf_counter()
    with database.connect() as connection:
        items = ProductRepository(connection).search_by_keywords(keyword, size)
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
