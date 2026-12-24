from ssl import create_default_context
from threading import Lock

from elasticsearch import ApiError, Elasticsearch, TransportError

from app.core.config import Settings
from app.core.errors import AppError
from user.product.schemas import ProductSearchComparisonItem


class ElasticsearchProductRepository:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: Elasticsearch | None = None
        self._lock = Lock()

    def _get_client(self) -> Elasticsearch:
        with self._lock:
            if self._client is None:
                settings = self.settings
                password = settings.elasticsearch_password
                if not (
                    settings.elasticsearch_url
                    and settings.elasticsearch_user
                    and password
                ):
                    raise AppError(
                        503,
                        "ELASTICSEARCH_NOT_CONFIGURED",
                        "Elasticsearch 접속 설정이 필요합니다.",
                    )
                try:
                    self._client = Elasticsearch(
                        settings.elasticsearch_url,
                        basic_auth=(
                            settings.elasticsearch_user,
                            password.get_secret_value(),
                        ),
                        ssl_context=create_default_context(
                            cafile=settings.elasticsearch_ca_cert
                        ),
                        request_timeout=5,
                        max_retries=0,
                    )
                except (ValueError, OSError) as exc:
                    raise AppError(
                        503,
                        "ELASTICSEARCH_NOT_CONFIGURED",
                        "Elasticsearch 접속 설정을 확인해 주세요.",
                    ) from exc
            return self._client

    def search_by_keywords(
        self, keyword: str, size: int
    ) -> list[ProductSearchComparisonItem]:
        name_field = self.settings.elasticsearch_product_name_field
        try:
            response = self._get_client().search(
                index=self.settings.elasticsearch_product_index,
                query={"match": {name_field: {"query": keyword, "operator": "and"}}},
                size=size,
                source_includes=[
                    "product_id",
                    "id",
                    "product_key",
                    "broadcast_key",
                    "broadcast_id",
                    "broadcast_title",
                    name_field,
                    "price",
                ],
                track_total_hits=False,
                allow_partial_search_results=False,
            )
        except (ApiError, TransportError) as exc:
            raise AppError(
                503,
                "ELASTICSEARCH_UNAVAILABLE",
                "Elasticsearch 검색을 처리할 수 없습니다.",
            ) from exc

        try:
            results = []
            for hit in response["hits"]["hits"]:
                source = hit["_source"]
                item = {
                    **source,
                    "id": source.get("product_id", source.get("id", hit["_id"])),
                    "name": source[name_field],
                }
                results.append(ProductSearchComparisonItem.model_validate(item))
            return results
        except (KeyError, TypeError, ValueError) as exc:
            raise AppError(
                503,
                "ELASTICSEARCH_INVALID_RESULT",
                "Elasticsearch 상품 색인을 확인해 주세요.",
            ) from exc

    def close(self) -> None:
        with self._lock:
            if self._client is not None:
                self._client.close()
                self._client = None
