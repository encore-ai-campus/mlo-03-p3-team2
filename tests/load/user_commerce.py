from collections.abc import Callable
from random import choice
from typing import Any
from uuid import uuid4

from locust import HttpUser, between, task
from locust.exception import StopUser


class CommerceUser(HttpUser):
    wait_time = between(1, 3)

    def request_json(
        self,
        method: str,
        path: str,
        validate: Callable[[Any], bool],
        *,
        body: dict | None = None,
        status: int = 200,
        name: str | None = None,
    ) -> Any:
        with self.client.request(
            method,
            path,
            json=body,
            name=name or path,
            timeout=10,
            allow_redirects=False,
            catch_response=True,
        ) as response:
            if response.status_code != status:
                response.failure(f"예상 상태 {status}, 실제 {response.status_code}")
            else:
                try:
                    data = response.json()
                    if validate(data):
                        return data
                except (ValueError, KeyError, TypeError, AttributeError):
                    pass
                response.failure("응답 형식 또는 처리 결과가 올바르지 않습니다.")
        # 실패한 장바구니를 다음 주문에 섞지 않는다.
        raise StopUser()

    def on_start(self) -> None:
        login_id = f"bench_{uuid4().hex}"
        credentials = {"login_id": login_id, "password": uuid4().hex}
        self.request_json(
            "POST",
            "/api/signup",
            lambda user: user["login_id"] == login_id,
            body={**credentials, "email": f"{login_id}@example.com"},
            status=201,
        )
        login = self.request_json(
            "POST",
            "/api/login",
            lambda data: data["token_type"] == "bearer" and bool(data["access_token"]),
            body=credentials,
        )
        self.client.headers["Authorization"] = f"Bearer {login['access_token']}"

    @task
    def checkout(self) -> None:
        page = self.request_json(
            "GET",
            "/api/products",
            lambda data: (
                "next_after_id" in data
                and any(item["stock_qty"] >= 2 for item in data["items"])
            ),
        )
        product = choice([item for item in page["items"] if item["stock_qty"] >= 2])
        product_id = product["id"]
        self.request_json(
            "GET",
            f"/api/products/{product_id}",
            lambda data: (
                data["id"] == product_id and isinstance(data["related_products"], list)
            ),
            name="/api/products/{product_id}",
        )

        def has_quantity(data: dict, quantity: int) -> bool:
            return any(
                item["product_id"] == product_id and item["quantity"] == quantity
                for item in data["items"]
            )

        self.request_json(
            "POST",
            "/api/cart/items",
            lambda cart: has_quantity(cart, 1),
            body={"product_id": product_id, "quantity": 1},
        )
        self.request_json(
            "PATCH",
            f"/api/cart/items/{product_id}",
            lambda cart: has_quantity(cart, 2),
            body={"quantity": 2},
            name="/api/cart/items/{product_id}",
        )
        order = self.request_json(
            "POST",
            "/api/orders",
            lambda data: type(data["id"]) is int and has_quantity(data, 2),
            status=201,
        )
        self.request_json(
            "GET",
            "/api/orders",
            lambda orders: (
                isinstance(orders, list)
                and any(item["id"] == order["id"] for item in orders)
            ),
        )
