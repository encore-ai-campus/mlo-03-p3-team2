from itertools import cycle
from random import choice

from configargparse import ArgumentParser
from locust import HttpUser, between, events, task

SEARCH_PATH = "/api/products/search"
COMPARISON_DATABASES = {"mariadb": "MariaDB", "es": "Elasticsearch"}
COMPARISON_TERMS = (
    "유기농",
    "한우",
    "밀키트",
    "양송이",
    "적양배추",
    "없는상품xyz",
    "파스타",
    "바나나",
)
RESULT_SIZE = 20
SEARCH_TERMS = (
    "버섯",
    "파스타",
    "바나나",
    "볶이",
    "달걀",
    "유기농",
    "브로콜리",
    "달걀볶음",
    "후라이",
    "냉장식품",
    "토마토파스타",
)


@events.init_command_line_parser.add_listener
def add_search_engine_option(parser: ArgumentParser) -> None:
    parser.add_argument(
        "--search-engine",
        choices=("product", *COMPARISON_DATABASES),
        default="product",
        help="상품 검색 API 선택",
    )


class ProductSearchUser(HttpUser):
    product_wait_time = between(1, 3)

    def on_start(self) -> None:
        self.search_engine = getattr(
            self.environment.parsed_options, "search_engine", "product"
        )
        if self.search_engine in COMPARISON_DATABASES:
            self.comparison_terms = cycle(COMPARISON_TERMS)

    def wait_time(self) -> float:
        if self.search_engine in COMPARISON_DATABASES:
            return 0
        return self.product_wait_time()

    @task
    def search_products(self) -> None:
        if self.search_engine in COMPARISON_DATABASES:
            self.search_comparison()
            return

        with self.client.get(
            SEARCH_PATH,
            params={"q": choice(SEARCH_TERMS), "limit": 20},
            name=SEARCH_PATH,
            timeout=10,
            allow_redirects=False,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                if response.status_code:
                    response.failure(f"검색 응답 상태 코드: {response.status_code}")
                return

            try:
                page = response.json()
            except ValueError:
                response.failure("검색 응답을 JSON으로 읽을 수 없습니다.")
                return

            if (
                not isinstance(page, dict)
                or not isinstance(page.get("items"), list)
                or "next_after_id" not in page
                or (
                    page["next_after_id"] is not None
                    and type(page["next_after_id"]) is not int
                )
            ):
                response.failure("검색 응답 형식이 올바르지 않습니다.")

    def search_comparison(self) -> None:
        path = f"/api/search/{self.search_engine}"
        keyword = next(self.comparison_terms)
        with self.client.get(
            path,
            params={"q": keyword, "size": RESULT_SIZE},
            name=path,
            timeout=10,
            allow_redirects=False,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                if response.status_code:
                    response.failure(f"검색 응답 상태 코드: {response.status_code}")
                return

            try:
                payload = response.json()
            except ValueError:
                response.failure("검색 응답을 JSON으로 읽을 수 없습니다.")
                return

            if (
                not isinstance(payload, dict)
                or payload.get("database") != COMPARISON_DATABASES[self.search_engine]
                or payload.get("keyword") != keyword
                or not isinstance(payload.get("results"), list)
                or type(payload.get("count")) is not int
                or payload["count"] != len(payload["results"])
                or payload["count"] > RESULT_SIZE
            ):
                response.failure("검색 응답 형식이 올바르지 않습니다.")
