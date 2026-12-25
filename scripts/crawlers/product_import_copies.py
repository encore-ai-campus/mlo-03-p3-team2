"""수집한 상품의 테스트용 복사본을 만듭니다."""

from collections.abc import Iterator, Sequence


def iter_test_rows(
    rows: Sequence[dict], copies: int, run_id: str, offset: int
) -> Iterator[dict]:
    for copy in range(1, copies + 1):
        suffix = f" [테스트 {copy}]"
        for row in rows:
            offset += 1
            yield {
                **row,
                "product_key": f"test:{run_id}:{offset}",
                "name": row["name"][: 160 - len(suffix)] + suffix,
            }
