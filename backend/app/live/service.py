from app.live.repository import BroadcastRepository, ProductRepository
from app.live.schemas import BroadcastSearchPage, ProductPage, ProductSearchPage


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
