from sqlalchemy import Connection, text

from app.live.schemas import ProductSearchItem


class ProductRepository:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    def search_by_name(
        self, keyword: str, after_id: int, limit: int
    ) -> list[ProductSearchItem]:
        # 검색어의 LIKE 와일드카드는 일반 문자로 처리합니다.
        escaped = keyword.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        rows = self.connection.execute(
            text(
                "SELECT id, product_key, broadcast_key, name, price "
                "FROM live_products "
                "WHERE id > :after_id AND name LIKE :pattern ESCAPE '!' "
                "ORDER BY id LIMIT :limit"
            ),
            {"after_id": after_id, "pattern": f"%{escaped}%", "limit": limit},
        ).mappings()
        return [ProductSearchItem.model_validate(row) for row in rows]

    def list_after_id(self, after_id: int, limit: int) -> list[ProductSearchItem]:
        rows = self.connection.execute(
            text(
                "SELECT id, product_key, broadcast_key, name, price "
                "FROM live_products "
                "WHERE id > :after_id "
                "ORDER BY id LIMIT :limit"
            ),
            {"after_id": after_id, "limit": limit},
        ).mappings()
        return [ProductSearchItem.model_validate(row) for row in rows]
