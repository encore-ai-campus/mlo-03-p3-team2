"""두 상품 수집기의 테스트 데이터 적재를 처리합니다."""

from collections.abc import Iterator, Sequence
from itertools import islice
from uuid import uuid4

from sqlalchemy import Connection, text


def save_test_copies(
    connection: Connection, rows: Sequence[dict[str, str | int]], copies: int
) -> str:
    run_id = uuid4().hex
    statement = text(
        """
        INSERT INTO live_products
            (product_key, broadcast_id, broadcast_key, name, price, image_url)
        VALUES (:product_key, :broadcast_id, :broadcast_key, :name, :price, :image_url)
        """
    )
    copies_iter = _test_rows(rows, copies, run_id)
    while batch := list(islice(copies_iter, 1000)):
        connection.execute(statement, batch)
    return run_id


def _test_rows(
    rows: Sequence[dict[str, str | int]], copies: int, run_id: str
) -> Iterator[dict[str, str | int]]:
    for copy in range(1, copies + 1):
        suffix = f" [테스트 {copy}]"
        for index, row in enumerate(rows):
            yield {
                **row,
                "product_key": f"test:{run_id}:{(copy - 1) * len(rows) + index + 1}",
                "name": str(row["name"])[: 160 - len(suffix)] + suffix,
            }
