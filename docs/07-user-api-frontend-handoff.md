# 07. 주문·카탈로그·채널 API 프론트 연동 가이드

`user` 서비스의 현재 API 계약이다. 화면 연동 상태는 [사용자 API 연동 현황](06-user-api-integration.md)에서 확인할 수 있다. 예시의 ID, 이름, 금액은 설명용 값이다.

로컬 Swagger는 [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)에서 열 수 있다. 아래는 전체 HTTP 경로다. 프론트의 [공통 요청 함수](../frontend/src/shared/api.js)는 기본 주소 `/api`를 붙이므로 `requestJson('/orders', options)`처럼 `/api` 뒤의 경로를 전달한다.

| 요청 | 로그인 | 성공 응답 |
| --- | --- | --- |
| `POST /api/orders` | 필요 | `201` 주문 객체 |
| `GET /api/orders` | 필요 | `200` 주문 배열 |
| `GET /api/categories` | 불필요 | `200` 카테고리 배열 |
| `GET /api/popular-keywords` | 불필요 | `200` 인기 검색어 배열 |
| `GET /api/channels/{channel_id}` | 불필요 | `200` 채널 객체 |
| `POST /api/channels/{channel_id}/follow` | 필요 | `200` 팔로우 후 채널 객체 |
| `DELETE /api/channels/{channel_id}/follow` | 필요 | `200` 팔로우 취소 후 채널 객체 |

로그인 필수 요청에는 `Authorization: Bearer <access_token>` 헤더를 붙인다. 표의 요청에는 본문이나 쿼리 파라미터가 필요 없다.

## 주문

```http
POST /api/orders
Authorization: Bearer <access_token>
```

서버가 로그인 회원의 장바구니 전체를 주문으로 저장하고 장바구니를 비운다. 금액은 서버가 계산한다. `201` 응답의 `pending`은 주문 저장 상태이며, 현재 API에는 결제 처리와 재고 확인·차감이 없다.

```json
{
  "id": 101,
  "order_number": "5aca1142d120472b89796dbb2f10e5f4",
  "status": "pending",
  "shipping_fee": 0,
  "total_amount": 18000,
  "created_at": "2026-12-27T04:10:00.000000",
  "items": [
    {
      "product_id": 7,
      "quantity": 2,
      "source_broadcast_id": null,
      "product_name_snapshot": "보습 크림",
      "list_price_snapshot": 10000,
      "discount_rate_snapshot": 10
    }
  ]
}
```

```http
GET /api/orders
Authorization: Bearer <access_token>
```

`200` 응답은 위와 같은 주문 객체의 배열이다. 현재 회원의 주문만 ID 내림차순으로 반환하며, 주문이 없으면 `[]`다. 상품명·정가·할인율은 주문 당시 값이므로 주문 내역에는 `items`의 `*_snapshot` 필드를 사용한다.

주문 요청이 성공하면 `GET /api/cart`로 빈 장바구니를 다시 읽을 수 있다. 요청 중에는 재제출을 막고, 응답을 받지 못했다면 다시 제출하기 전에 주문 내역과 장바구니를 확인한다. 서버의 주문 저장이 실패하면 기존 장바구니가 유지된다.

## 카탈로그

`GET /api/categories`의 `200` 응답 예시다. 방송 목록을 카테고리로 필터링할 때는 숫자 `id` 대신 `code`를 사용한다. 예를 들어 `GET /api/broadcasts?category=beauty`로 조회한다.

```json
[
  { "id": 1, "code": "beauty", "name": "뷰티", "icon_emoji": "💄", "display_order": 1 }
]
```

`GET /api/popular-keywords`의 `200` 응답 예시다. 활성 검색어만 반환하고, 검색어 선택 시 `keyword`를 검색어로 사용한다.

```json
[
  { "id": 1, "keyword": "보습 크림", "display_order": 1 }
]
```

두 응답 모두 JSON 배열을 바로 반환한다. `display_order` 오름차순이며, 순서가 같으면 `id` 오름차순이다. 항목이 없으면 `200`과 `[]`를 반환한다.

## 채널

```http
GET /api/channels/1
```

```http
POST /api/channels/1/follow
Authorization: Bearer <access_token>
```

```http
DELETE /api/channels/1/follow
Authorization: Bearer <access_token>
```

세 요청 모두 `200`과 같은 형태의 채널 객체를 반환한다. 팔로우와 취소는 현재 회원에게만 적용된다. 같은 요청을 반복해도 팔로워 수는 중복해서 늘거나 줄지 않는다.

```json
{
  "id": 1,
  "name": "예시 채널",
  "avatar_emoji": null,
  "avatar_url": null,
  "follower_count": 4
}
```

`follower_count`는 전체 팔로워 수다. 현재 회원의 팔로우 여부를 나타내는 `is_following` 필드가 없어서, 채널 상세 응답만으로 첫 진입이나 새로고침 시 버튼 상태를 복원할 수 없다.

## 오류 응답과 화면 처리

오류 응답은 `error.code`와 `error.message`를 제공한다. 예를 들어 빈 장바구니에 주문을 요청하면 `400`과 아래 JSON을 반환한다.

```json
{
  "error": {
    "code": "EMPTY_CART",
    "message": "장바구니가 비어 있습니다."
  }
}
```

| HTTP | `error.code` | 발생 조건과 화면 처리 |
| --- | --- | --- |
| `400` | `EMPTY_CART` | 빈 장바구니로 주문 요청. 장바구니를 다시 조회하고 빈 상태를 표시한다. |
| `401` | `LOGIN_REQUIRED` | 주문·팔로우 요청에 토큰이 없음. 로그인을 안내한다. |
| `401` | `INVALID_TOKEN` | 토큰 만료 또는 유효하지 않은 인증 정보. 다시 로그인을 안내한다. |
| `404` | `NOT_FOUND` | 없는 채널 상세 조회 또는 팔로우 취소. 채널을 찾을 수 없다는 상태를 표시한다. |
| `409` | `DATA_CONFLICT` | 없는 채널 팔로우 또는 주문 저장 중 데이터 제약 위반. 성공 상태로 바꾸기 전에 채널이나 장바구니를 다시 조회한다. |
| `422` | `VALIDATION_ERROR` | `channel_id`에 `abc`처럼 정수로 해석할 수 없는 값을 보냄. 호출에 사용한 ID를 확인한다. |
| `503` | `DATABASE_UNAVAILABLE` | DB 요청 처리 실패. 오류 상태를 표시하고 재시도할 수 있게 한다. |

현재 없는 채널에 대한 팔로우 등록은 `409`, 상세 조회와 팔로우 취소는 `404`다. 화면에서는 목록의 `200 + []`와 요청 실패를 구분한다.

주문·채널 응답과 `400`·`401`·`404`·`409`·`422` 사례는 테스트용 MariaDB에서 확인했다. `503`은 공통 DB 오류 처리 코드에 정의된 응답이다. [주문 라우터](../backend/user/commerce/router.py) · [카탈로그 라우터](../backend/user/catalog/router.py) · [공통 DB 오류 처리](../backend/user/db.py)
