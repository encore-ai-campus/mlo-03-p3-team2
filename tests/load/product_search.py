from random import choice

from locust import HttpUser, between, task

SEARCH_PATH = "/api/products/search"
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


class ProductSearchUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def search_products(self) -> None:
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
