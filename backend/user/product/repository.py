from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from app.core.config import ProductDbLayout
from user.product.schemas import (
    BroadcastSearchItem,
    ProductCreate,
    ProductDetail,
    ProductSearchItem,
    ProductUpdate,
    RelatedProduct,
)


class DuplicateProductError(Exception):
    pass


def _contains_pattern(keyword: str) -> str:
    # 검색어의 LIKE 와일드카드는 일반 문자로 처리합니다.
    escaped = keyword.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


class ProductRepository:
    def __init__(
        self, connection: Connection, layout: ProductDbLayout = "legacy"
    ) -> None:
        self.connection = connection
        self.layout = layout

    def _list_source(self) -> tuple[str, str]:
        if self.layout == "split":
            return (
                "b.broadcast_key",
                "live_products AS p JOIN broadcast_catalog AS b ON b.id = p.broadcast_id",
            )
        return "p.broadcast_key", "live_products AS p"

    def find_by_id(self, product_id: int) -> ProductDetail | None:
        if self.layout == "split":
            broadcast_key, broadcast_table = "b.broadcast_key", "broadcast_catalog"
        else:
            broadcast_key, broadcast_table = "p.broadcast_key", "live_broadcasts"
        row = (
            self.connection.execute(
                text(
                    f"SELECT p.id, p.product_key, p.broadcast_id, {broadcast_key}, "
                    "b.title AS broadcast_title, p.name, p.price, p.description, "
                    "p.image_url, p.created_at, p.updated_at "
                    "FROM live_products AS p "
                    f"JOIN {broadcast_table} AS b ON b.id = p.broadcast_id "
                    "WHERE p.id = :product_id"
                ),
                {"product_id": product_id},
            )
            .mappings()
            .one_or_none()
        )
        return ProductDetail.model_validate(row) if row is not None else None

    def list_related(self, broadcast_id: int, product_id: int) -> list[RelatedProduct]:
        rows = self.connection.execute(
            text(
                "SELECT id, name, price, image_url FROM live_products "
                "WHERE broadcast_id = :broadcast_id AND id <> :product_id "
                "ORDER BY id LIMIT 4"
            ),
            {"broadcast_id": broadcast_id, "product_id": product_id},
        ).mappings()
        return [RelatedProduct.model_validate(row) for row in rows]

    def create(self, payload: ProductCreate, broadcast_key: str) -> int:
        columns = "product_key, broadcast_id, name, price, description, image_url"
        values = ":product_key, :broadcast_id, :name, :price, :description, :image_url"
        params = payload.model_dump()
        if self.layout == "legacy":
            columns += ", broadcast_key"
            values += ", :broadcast_key"
            params["broadcast_key"] = broadcast_key
        try:
            result = self.connection.execute(
                text(f"INSERT INTO live_products ({columns}) VALUES ({values})"),
                params,
            )
        except IntegrityError as exc:
            raise DuplicateProductError from exc
        return result.lastrowid

    def update(self, product_id: int, payload: ProductUpdate) -> None:
        self.connection.execute(
            text(
                "UPDATE live_products SET name = :name, price = :price, "
                "description = :description, image_url = :image_url, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = :product_id"
            ),
            {**payload.model_dump(), "product_id": product_id},
        )

    def commit(self) -> None:
        self.connection.commit()

    def count_by_name(self, keyword: str) -> int:
        return self.connection.execute(
            text(
                "SELECT COUNT(*) FROM live_products WHERE name LIKE :pattern ESCAPE '!'"
            ),
            {"pattern": _contains_pattern(keyword)},
        ).scalar_one()

    def search_by_name(
        self, keyword: str, after_id: int, limit: int
    ) -> list[ProductSearchItem]:
        return self._search_by_terms([keyword], after_id, limit)

    def search_by_keywords(self, keyword: str, size: int) -> list[ProductSearchItem]:
        return self._search_by_terms(keyword.split(), 0, size)

    def _search_by_terms(
        self, terms: list[str], after_id: int, limit: int
    ) -> list[ProductSearchItem]:
        broadcast_key, source = self._list_source()
        predicates = ["p.id > :after_id"]
        params: dict[str, str | int] = {"after_id": after_id, "limit": limit}
        for index, term in enumerate(terms):
            key = f"pattern_{index}"
            predicates.append(f"p.name LIKE :{key} ESCAPE '!'")
            params[key] = _contains_pattern(term)

        where_clause = " AND ".join(predicates)
        rows = self.connection.execute(
            text(
                f"SELECT p.id, p.product_key, {broadcast_key}, p.name, p.price, p.image_url "
                f"FROM {source} "
                f"WHERE {where_clause} "
                "ORDER BY p.id LIMIT :limit"
            ),
            params,
        ).mappings()
        return [ProductSearchItem.model_validate(row) for row in rows]

    def list_after_id(self, after_id: int, limit: int) -> list[ProductSearchItem]:
        broadcast_key, source = self._list_source()
        rows = self.connection.execute(
            text(
                f"SELECT p.id, p.product_key, {broadcast_key}, p.name, p.price, p.image_url "
                f"FROM {source} "
                "WHERE p.id > :after_id "
                "ORDER BY p.id LIMIT :limit"
            ),
            {"after_id": after_id, "limit": limit},
        ).mappings()
        return [ProductSearchItem.model_validate(row) for row in rows]


class BroadcastRepository:
    def __init__(
        self, connection: Connection, layout: ProductDbLayout = "legacy"
    ) -> None:
        self.connection = connection
        self.broadcast_table, self.video_table = (
            ("broadcast_catalog", "video_search_items")
            if layout == "split"
            else ("live_broadcasts", "live_videos")
        )

    def find_key_by_id(self, broadcast_id: int) -> str | None:
        return self.connection.execute(
            text(
                f"SELECT broadcast_key FROM {self.broadcast_table} WHERE id = :broadcast_id"
            ),
            {"broadcast_id": broadcast_id},
        ).scalar_one_or_none()

    def search_by_title(
        self, keyword: str, after_id: int, limit: int
    ) -> list[BroadcastSearchItem]:
        rows = self.connection.execute(
            text(
                "SELECT v.id, b.broadcast_key, b.title AS broadcast_title, "
                "v.title AS video_title, v.playback_type "
                f"FROM {self.video_table} AS v "
                f"JOIN {self.broadcast_table} AS b ON b.id = v.broadcast_id "
                "WHERE v.id > :after_id AND v.playback_type IN ('live', 'replay') "
                "AND (b.title LIKE :pattern ESCAPE '!' OR v.title LIKE :pattern ESCAPE '!' "
                "OR EXISTS (SELECT 1 FROM live_products AS p "
                "WHERE p.broadcast_id = b.id AND p.name LIKE :pattern ESCAPE '!')) "
                "ORDER BY v.id LIMIT :limit"
            ),
            {
                "after_id": after_id,
                "pattern": _contains_pattern(keyword),
                "limit": limit,
            },
        ).mappings()
        return [BroadcastSearchItem.model_validate(row) for row in rows]
