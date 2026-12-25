from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy import Connection
from sqlalchemy.exc import IntegrityError

from app.core.errors import AppError


def get_conn(request: Request) -> Iterator[Connection]:
    with request.app.state.database.connect() as conn:
        try:
            yield conn
            conn.commit()
        except IntegrityError as exc:
            raise AppError(
                409, "DATA_CONFLICT", "중복 값 또는 연결된 데이터를 확인해 주세요."
            ) from exc


Conn = Annotated[Connection, Depends(get_conn, scope="function")]
Limit = Annotated[int, Query(ge=1, le=100)]
Cursor = Annotated[int, Query(ge=0)]
Keyword = Annotated[str, Query(min_length=1, max_length=80, pattern=r"\S")]


def page(items: list[dict], limit: int) -> dict:
    return {
        "items": items[:limit],
        "next_after_id": items[limit - 1]["id"] if len(items) > limit else None,
    }


def calc_sale_price(list_price: int, discount_rate: int) -> int:
    # 프론트의 Math.round처럼 정확히 5원인 경우 올림합니다.
    return (list_price * (100 - discount_rate) + 500) // 1000 * 10
