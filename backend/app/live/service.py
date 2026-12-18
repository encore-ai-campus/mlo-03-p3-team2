from app.live.repository import ProductRepository
from app.live.schemas import ProductSearchPage


class ProductSearchService:
    def __init__(self, repository: ProductRepository) -> None:
        self.repository = repository

    def search(self, keyword: str, after_id: int, limit: int) -> ProductSearchPage:
        matches = self.repository.search_by_name(keyword, after_id, limit + 1)
        items = matches[:limit]
        return ProductSearchPage(
            items=items,
            next_after_id=items[-1].id if len(matches) > limit else None,
        )
