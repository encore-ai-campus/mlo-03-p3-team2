"""Enshora 상품 상세 팬아웃 부하테스트.

서버 DB에 backend/user/product/fanout_repository.py의 쿼리가 사용하는 스키마와 데이터가 있어야 합니다.
101, 102는 테스트 DB의 products.id로 바꿉니다.

python -m locust -f tests/load/product_detail_fanout.py --headless -H http://127.0.0.1:8000 `
    -u 10 -r 2 -t 30s --product-ids 101 102 --csv product-detail-fanout
"""

from argparse import ArgumentTypeError
from itertools import cycle

from configargparse import ArgumentParser as LocustArgumentParser
from locust import HttpUser, constant, events, task

FANOUT_PATH = "/api/load-tests/product-details/{product_id}/fanout"
MAX_PRODUCT_ID = 2**64 - 1


def parse_product_id(value: str) -> int:
    try:
        product_id = int(value)
    except ValueError as exc:
        raise ArgumentTypeError("상품 ID는 정수여야 합니다.") from exc
    if not 1 <= product_id <= MAX_PRODUCT_ID:
        raise ArgumentTypeError("상품 ID는 양의 BIGINT UNSIGNED 범위여야 합니다.")
    return product_id


@events.init_command_line_parser.add_listener
def add_product_ids_option(parser: LocustArgumentParser) -> None:
    parser.add_argument(
        "--product-ids",
        type=parse_product_id,
        nargs="+",
        default=[1],
        help="조회할 products.id 목록 (공백 구분)",
    )


class ProductDetailFanoutUser(HttpUser):
    wait_time = constant(0)

    def on_start(self) -> None:
        product_ids = getattr(self.environment.parsed_options, "product_ids", [1])
        self.product_ids = cycle(product_ids)

    @task
    def read_product_detail(self) -> None:
        product_id = next(self.product_ids)
        with self.client.get(
            FANOUT_PATH.format(product_id=product_id),
            name=FANOUT_PATH,
            timeout=15,
            allow_redirects=False,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                if response.status_code:
                    response.failure(
                        f"상품 상세 응답 상태 코드: {response.status_code}"
                    )
                return

            try:
                payload = response.json()
            except ValueError:
                response.failure("상품 상세 응답을 JSON으로 읽을 수 없습니다.")
                return

            if (
                not isinstance(payload, dict)
                or type(payload.get("product_id")) is not int
                or payload["product_id"] != product_id
                or type(payload.get("row_count")) is not int
                or payload["row_count"] < 1
            ):
                response.failure("요청한 상품 ID 또는 조회 행 수가 올바르지 않습니다.")
