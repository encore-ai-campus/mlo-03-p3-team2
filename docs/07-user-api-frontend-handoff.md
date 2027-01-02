# 07. User API 프론트 연동 가이드 (주문·장바구니·카탈로그·상품)

`backend/user/` (`:8000`) 서비스의 핵심 API 계약 가이드입니다. 전체 4개 서비스의 연동 현황은 [06-user-api-integration.md](06-user-api-integration.md)에서 확인할 수 있습니다. 예시의 ID·이름·금액은 설명용 값입니다.

로컬 Swagger는 `http://127.0.0.1:8000/docs`에서 확인할 수 있습니다. 프론트의 공통 요청 함수([frontend/src/shared/api.js](../frontend/src/shared/api.js))는 기본 접두사 `/api`를 붙이므로 `requestJson('/orders', options)`처럼 `/api` 뒤 경로만 전달합니다.

| 요청 | 인증 | 성공 응답 |
| --- | --- | --- |
| `GET /api/categories` | 불필요 | `200` 카테고리 배열 |
| `GET /api/popular-keywords` | 불필요 | `200` 인기 검색어 배열 |
| `POST /api/search-events` | 불필요 | `204` 검색 이벤트 발행 (`{event_id, keyword}`) |
| `GET /api/products`, `/api/products/search` | 불필요 | `200` 상품 페이지 (`items`, `next_after_id`), 검색은 `total_count` 포함 |
| `GET /api/products/{product_id}` | 불필요 | `200` 상품 상세 객체 (연결 방송 요약 포함) |
| `POST /api/products`, `PUT /api/products/{product_id}` | **Admin Bearer 필수** | `201` / `200` 상품 객체 (`channel_id` 없음) |
| `GET /api/cart` | User JWT 필수 | `200` 장바구니 객체 |
| `POST /api/cart/items` | User JWT 필수 | `200` 장바구니 객체 |
| `PATCH /api/cart/items/{product_id}` | User JWT 필수 | `200` 장바구니 객체 |
| `DELETE /api/cart/items/{product_id}` | User JWT 필수 | `200` 장바구니 객체 |
| `POST /api/product-views` | 불필요 | `204` 방송별 상품 조회 기록 |
| `POST /api/orders/test-payments` | User JWT 필수 | `201` 테스트 결제 주문 |
| `POST /api/orders/{order_id}/cancellations` | User JWT 필수 | `200` 취소 주문 |
| `POST /api/orders/{order_id}/refunds` | User JWT 필수 | `200` 환불 주문 |
| `POST /api/orders` | User JWT 필수 | `201` 주문 객체 |
| `GET /api/orders` | User JWT 필수 | `200` 주문 배열 |

> **채널·팔로우 API 제거 안내**: 기존 `GET /api/channels/{channel_id}`, `POST/DELETE /api/channels/{channel_id}/follow` 엔드포인트는 `018-remove-channel-and-follows`에서 삭제되어 `404`를 반환합니다. 상품·장바구니 응답에서도 `channel_id`·`channel_name`이 제거되었습니다.

---

## 1. 장바구니와 주문

### 장바구니 결제와 주문 내역

1. 장바구니는 `subtotal`, `shipping_fee`, `total_amount`를 표시합니다. 유료 배송 상품이 하나라도 있고 소계가 30,000원 미만이면 배송비는 3,000원입니다. 그 외에는 무료입니다.
2. [장바구니](../frontend/src/features/live/components/CartDrawer.vue)는 [주문 클라이언트](../frontend/src/features/live/api/orders.js)를 통해 `POST /api/orders/test-payments`에 `request_id`(UUID)와 배송비 포함 `total_amount`를 보냅니다. `TEST_PAYMENT_ENABLED`가 꺼져 있으면 `404`를 반환합니다.
3. 서버는 금액을 확인한 뒤 `paid` 주문을 저장하고 장바구니를 비웁니다. 응답을 받지 못하면 같은 회원·요청 ID·금액으로 재시도해 기존 주문을 확인합니다.
4. 주문 내역에서 `pending`은 `cancellations`로 취소하고 `paid` 테스트 주문은 `refunds`로 환불합니다. 각각 `cancelled`, `refunded`로 바뀝니다. 외부 PG와 정산은 보류 중입니다.

### 일반 주문 저장과 조회

```http
POST /api/orders
Authorization: Bearer <user_access_token>
```

서버가 로그인 회원의 장바구니 전체를 주문으로 저장하고 장바구니를 비웁니다. 금액은 서버가 계산합니다. `201` 응답의 `pending`은 주문 저장 상태이며, 외부 실결제(PG)와 재고 차감은 포함하지 않습니다.

```json
{
  "id": 101,
  "order_number": "5aca1142d120472b89796dbb2f10e5f4",
  "status": "pending",
  "payment_kind": null,
  "paid_at": null,
  "cancelled_at": null,
  "refunded_at": null,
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
Authorization: Bearer <user_access_token>
```

`200` 응답은 위와 같은 주문 객체의 배열입니다. 현재 회원의 주문만 ID 내림차순으로 반환하며, 주문이 없으면 `[]`입니다. 주문 내역 화면에서는 `items`의 `*_snapshot` 필드를 표시합니다.

- 방송 상품 링크로 상세 화면을 열 때 `POST /api/product-views`에 `view_id`(UUID), `product_id`, `broadcast_id`를 보냅니다. 재시도 시 같은 `view_id`를 사용합니다.
- 상세 조회 `GET /api/products/{product_id}` 자체는 조회 기록을 생성하지 않습니다.

---

## 2. 카탈로그 (`GET /api/categories`, `GET /api/popular-keywords`)

`GET /api/categories`는 카테고리 목록을 반환합니다. Live 방송 목록을 카테고리로 필터링할 때는 숫자 `id` 대신 `code`를 사용합니다(예: `GET /api/live/broadcasts?category=beauty`).

```json
[
  {
    "id": 1,
    "code": "beauty",
    "name": "뷰티",
    "icon_emoji": "💄",
    "display_order": 1
  }
]
```

`GET /api/popular-keywords`는 인기 검색어 목록을 `display_order`, `id` 오름차순으로 반환합니다.

```json
[
  {
    "id": 1,
    "keyword": "보습 크림",
    "display_order": 1
  }
]
```

---

## 3. 상품 등록·수정 (`POST /api/products`, `PUT /api/products/{product_id}`)

관리자 콘솔(`admin.enshora.kro.kr`)에서는 현재 상품 등록(`POST /api/products`)이 연동되어 있으며([console.js](../frontend/src/features/admin/api/console.js)), 수정(`PUT /api/products/{product_id}`)은 백엔드 API가 구현되어 있습니다. 두 요청 모두 **`Authorization: Bearer <admin_access_token>`** 헤더가 필요하며, User 서비스가 Admin `GET /api/admin/me`로 활성 관리자 여부를 확인한 뒤 `enshora_user.products`에 저장합니다.

- 요청 본문에서 `channel_id`는 제거되었습니다.
- 상품 상세(`GET /api/products/{product_id}`)의 연결 방송 요약은 Live CDC로 동기화된 로컬 `broadcast_catalog`·`broadcast_product_catalog` 조회본에서 읽습니다.

---

## 4. 공통 오류 응답 (`AppError`)

[backend/user/errors.py](../backend/user/errors.py)의 표준 오류 형식(`{"error": {"code", "message"}}`)을 따릅니다.

```json
{
  "error": {
    "code": "LOGIN_REQUIRED",
    "message": "로그인이 필요합니다."
  }
}
```

| 상태 코드 | 주요 `error.code` | 프론트 처리 기준 |
| --- | --- | --- |
| `400` / `422` | `VALIDATION_ERROR`, `EMPTY_CART` | 입력값 검증 안내 또는 장바구니 비어 있음 안내 |
| `401` | `LOGIN_REQUIRED`, `INVALID_TOKEN` | 로그인 페이지(`/login`) 이동 또는 토큰 재확인 |
| `403` | `ADMIN_REQUIRED` | 관리자 권한 필요 안내 |
| `404` | `NOT_FOUND` | 존재하지 않는 상품·리소스 안내 |
| `409` | `PAYMENT_AMOUNT_CHANGED`, `INSUFFICIENT_STOCK` | 장바구니를 다시 조회해 금액·재고 확인 |
| `409` | `PAYMENT_REQUEST_CONFLICT`, `ORDER_STATUS_CONFLICT` | 요청 정보와 최신 주문 상태 확인 |
| `503` | `ADMIN_UNAVAILABLE`, `DATABASE_UNAVAILABLE` | 일시적 서비스 오류 안내 (목업 데이터로 덮지 않음) |
