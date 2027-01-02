import ssl
from typing import Any

import httpx
from pydantic import BaseModel, Field

from user.config import Settings

MAX_PRODUCT_ID = 2**63 - 1


class _ProductHit(BaseModel):
    id: int = Field(gt=0, le=MAX_PRODUCT_ID)
    name: str
    category_id: int | None = None


def create_search_client(settings: Settings) -> httpx.Client:
    verify = ssl.create_default_context(cafile=settings.elasticsearch_ca_cert)
    auth = None
    if settings.elasticsearch_user and settings.elasticsearch_password:
        auth = (
            settings.elasticsearch_user,
            settings.elasticsearch_password.get_secret_value(),
        )
    return httpx.Client(
        base_url=f"{str(settings.elasticsearch_url).rstrip('/')}/{settings.elasticsearch_product_index}/",
        auth=auth,
        verify=verify,
        timeout=1.0,
        trust_env=False,
    )


def search_index(
    client: httpx.Client,
    term: str,
    category_id: int | None,
    after_id: int,
    limit: int,
    offset: int,
) -> tuple[list[_ProductHit], int]:
    filters: list[dict[str, Any]] = [{"wildcard": {"name.keyword": f"*{term}*"}}]
    if category_id is not None:
        filters.append({"term": {"category_id": category_id}})
    response = client.post(
        "_search",
        params={"allow_partial_search_results": "false"},
        json={
            "query": {"bool": {"filter": filters}},
            "post_filter": {"range": {"id": {"gt": after_id}}},
            # 커서는 목록에만 적용합니다. 집계에는 검색어와 카테고리만 적용됩니다.
            "aggs": {"total_count": {"filter": {"match_all": {}}}},
            "track_total_hits": False,
            "sort": [{"id": "asc"}],
            "from": offset,
            "size": limit + 1,
            "_source": ["id", "name", "category_id"],
        },
    )
    response.raise_for_status()
    data = response.json()
    if data["timed_out"] is not False or data["_shards"]["failed"] != 0:
        raise ValueError("Elasticsearch 검색 응답이 완료되지 않았습니다.")
    total_count = data["aggregations"]["total_count"]["doc_count"]
    hits = [
        _ProductHit.model_validate(hit["_source"], strict=True)
        for hit in data["hits"]["hits"]
    ]
    ids = [hit.id for hit in hits]
    if (
        type(total_count) is not int
        or total_count < 0
        or len(ids) > limit + 1
        or (ids and (ids[0] <= after_id or len(ids) + offset > total_count))
        or ids != sorted(set(ids))
    ):
        raise ValueError("Elasticsearch 검색 페이지가 유효하지 않습니다.")
    return hits, total_count
