# 06. 4개 서비스 API와 프론트엔드 연동 현황

Enshora `main` MSA 구조(`user`·`live`·`video`·`admin`)의 실제 라우터와 [frontend/](../frontend/README.md) 호출 코드를 대조한 연동 기준표입니다. 상세 요청/응답 스키마는 각 서비스의 `schemas.py`와 FastAPI OpenAPI(`/docs`)를 단일 출처로 삼습니다.

- **게이트웨이 라우팅**: [infra/haproxy/haproxy.cfg](../infra/haproxy/haproxy.cfg)
  - `/api/admin*` → `admin` (`:8100`)
  - `/api/video*` → `video` (`:8200`)
  - `/api/live*` 및 기존 `/api/broadcasts*`·`/api/studio*` 조회 → `live` (`.173:8000`)
  - 기존 `/api/broadcasts/{route_key}/(likes|chat)`·`/api/studio/*` 쓰기(non-GET) → HAProxy가 **HTTP 410** 반환
  - 나머지 공개 `/api/*` → `user` (`:8000`)
- **로컬 개발 주의**: [frontend/vite.config.js](../frontend/vite.config.js)는 현재 모든 `/api` 요청을 `http://127.0.0.1:8000`(`user`)으로만 프록시합니다. 로컬에서 4개 서비스를 동시에 띄워 테스트하려면 로컬 리버스 프록시 또는 서비스별 포트 라우팅 설정이 필요합니다.

---

## 1. User 서비스 (`backend/user/`, `:8000`)

| 도메인 | 메서드 | 경로 | 인증 | 프론트 연동 | 호출 위치 |
| --- | --- | --- | --- | --- | --- |
| 인증 | `POST` | `/api/signup` | 없음 | 연동 | [auth.js](../frontend/src/features/auth/api/auth.js) |
| 인증 | `POST` | `/api/login` | 없음 | 연동 | [auth.js](../frontend/src/features/auth/api/auth.js) |
| 인증 | `GET` | `/api/me` | User JWT | 연동 | [useSession.js](../frontend/src/features/auth/hooks/useSession.js) |
| 카탈로그 | `GET` | `/api/categories` | 없음 | 연동 | [broadcastCatalog.js](../frontend/src/features/live/data/broadcastCatalog.js) |
| 카탈로그 | `GET` | `/api/popular-keywords` | 없음 | 연동 | [broadcastCatalog.js](../frontend/src/features/live/data/broadcastCatalog.js) |
| 카탈로그 | `POST` | `/api/search-events` | 없음 | 연동 (검색창·인기 검색어) | [catalog.js](../frontend/src/features/live/api/catalog.js) |
| 상품 | `GET` | `/api/products` | 없음 | 연동 (관리자 방송 상품 선택) | [console.js](../frontend/src/features/admin/api/console.js) |
| 상품 | `POST` | `/api/product-views` | 없음 | 연동 (방송에서 상품 상세 진입) | [catalog.js](../frontend/src/features/live/api/catalog.js) |
| 상품 | `GET` | `/api/products/search` | 없음 | 연동 | [catalog.js](../frontend/src/features/live/api/catalog.js) |
| 상품 | `GET` | `/api/products/{product_id}` | 없음 | 연동 | [catalog.js](../frontend/src/features/live/api/catalog.js) |
| 상품 | `POST` | `/api/products` | **Admin Bearer** | 연동 (관리자) | [console.js](../frontend/src/features/admin/api/console.js) |
| 상품 | `PUT` | `/api/products/{product_id}` | **Admin Bearer** | 백엔드 구현 | [product/router.py](../backend/user/product/router.py) |
| 커머스 | `GET` | `/api/cart` | User JWT | 연동 | [cart.js](../frontend/src/features/live/api/cart.js) |
| 커머스 | `POST` | `/api/cart/items` | User JWT | 연동 | [cart.js](../frontend/src/features/live/api/cart.js) |
| 커머스 | `PATCH` | `/api/cart/items/{product_id}` | User JWT | 연동 | [cart.js](../frontend/src/features/live/api/cart.js) |
| 커머스 | `DELETE` | `/api/cart/items/{product_id}` | User JWT | 연동 | [cart.js](../frontend/src/features/live/api/cart.js) |
| 커머스 | `POST` | `/api/orders` | User JWT | 클라이언트 제공 (일반 주문 저장) | [orders.js](../frontend/src/features/live/api/orders.js) |
| 커머스 | `POST` | `/api/orders/test-payments` | User JWT | 연동 (장바구니 테스트 결제) | [orders.js](../frontend/src/features/live/api/orders.js) |
| 커머스 | `POST` | `/api/orders/{order_id}/cancellations` | User JWT | 연동 (미결제 주문 취소) | [orders.js](../frontend/src/features/live/api/orders.js) |
| 커머스 | `POST` | `/api/orders/{order_id}/refunds` | User JWT | 연동 (테스트 결제 환불) | [orders.js](../frontend/src/features/live/api/orders.js) |
| 커머스 | `GET` | `/api/orders` | User JWT | 연동 (`/orders`) | [orders.js](../frontend/src/features/live/api/orders.js) |

- 상품 검색 화면은 `limit=20`과 `offset=(페이지-1)×20`으로 조회하고 `total_count`로 페이지 수를 계산합니다. 기존 `after_id`와 `next_after_id`도 사용할 수 있습니다.
- 채널·팔로우 API(`/api/channels/*`)는 `018-remove-channel-and-follows`에서 삭제되어 404를 반환합니다.
- 내부 크롤러 API(`/api/internal/crawler-*`)는 HAProxy 내부 포트 `8443` 전용이며 외부 공개 경로에서 차단됩니다.

---

## 2. Live 서비스 (`backend/live/`, `.173:8000`)

| 기능 | 메서드 | 경로 | 인증 | 프론트 연동 |
| --- | --- | --- | --- | --- |
| 방송 목록 | `GET` | `/api/live/broadcasts` | 없음 | 연동 ([liveBroadcasts.js](../frontend/src/features/live/api/liveBroadcasts.js)) |
| 방송 생성 | `POST` | `/api/live/broadcasts` | **Admin Bearer** | 연동 (관리자 홈) |
| 방송 선택지 | `GET` | `/api/live/broadcasts/options` | 없음 | 연동 (카테고리 목록) |
| 방송 검색 | `GET` | `/api/live/broadcasts/search` | 없음 | 연동 (검색 화면) |
| 방송 상세 | `GET` | `/api/live/broadcasts/{route_key}` | 없음 | 연동 (이용자·관리자 방송 상세) |
| 방송 이력 | `GET` | `/api/live/broadcasts/history` | 없음 | [백엔드 구현](../backend/live/broadcast/router.py) |
| 방송 삭제 | `DELETE` | `/api/live/broadcasts/{route_key}` | Admin Bearer | 연동 (관리자) |
| 상품 연결 | `POST` | `/api/live/broadcasts/{route_key}/products` | Admin Bearer | 연동 (카테고리·검색으로 선택) |
| 상품 해제 | `DELETE` | `/api/live/broadcasts/{route_key}/products/{product_id}` | Admin Bearer | 연동 (관리자) |
| 대표 상품 지정 | `PUT` | `/api/live/broadcasts/{route_key}/products/{product_id}/representative` | Admin Bearer | 연동 (관리자) |
| 시청 기록 | `POST` | `/api/live/broadcasts/{route_key}/watches` | 없음 | 연동 (브라우저 ID) |
| 좋아요 조회 | `GET` | `/api/live/broadcasts/{route_key}/likes` | User JWT 선택 | 연동 (개수·회원별 상태) |
| 좋아요 등록·취소 | `POST` | `/api/live/broadcasts/{route_key}/likes` | User JWT | 연동 ([liveBroadcasts.js](../frontend/src/features/live/api/liveBroadcasts.js)) |
| 채팅 조회/작성/WS | `GET`/`POST`/`WS` | `/api/live/broadcasts/{route_key}/chat` | `GET` 없음 / `POST`·`WS` 작성 User JWT | 연동 (실시간 채팅) |
| 방송 공지 | `PUT`/`DELETE` | `/api/live/broadcasts/{route_key}/notice` | **Admin Bearer** | 연동 (관리자 송출 화면) |
| 스튜디오 방송 목록 | `GET` | `/api/live/studio/broadcasts` | 없음 | 연동 ([studio.js](../frontend/src/features/live/api/studio.js)) |
| 스튜디오 세션 제어 | `POST`/`PATCH` | `/api/live/studio/{route_key}/sessions/start`, `/api/live/studio/sessions/{session_id}`, `/api/live/studio/sessions/{session_id}/end` | **Admin Bearer** | 연동 ([studio.js](../frontend/src/features/live/api/studio.js)) |

- 방송 검색 화면은 상품과 별도로 `limit=20`과 `offset=(페이지-1)×20`을 보내고 `total_count`로 페이지 수를 계산합니다. 검색 카드는 기존 방송 목록과 같은 썸네일, 대표 상품, 시청자 수와 방송 시각을 사용합니다.
- [Live 라우터](../backend/live/broadcast/router.py)는 좋아요 수와 상품 목록 변경을 같은 방송의 채팅 WebSocket으로 전송합니다. 좋아요 조회는 비회원도 가능하며 등록·취소에는 로그인이 필요합니다.

---

## 3. Video 서비스 (`backend/video/`, `:8200`)

| 기능 | 메서드 | 경로 | 인증 | 프론트 연동 |
| --- | --- | --- | --- | --- |
| 숏클립 목록·상세 | `GET` | `/api/video/clips`, `/api/video/clips/{route_key}` | 없음 | 연동 ([videoAssets.js](../frontend/src/features/live/api/videoAssets.js)) |
| 다시보기 목록·상세 | `GET` | `/api/video/replays`, `/api/video/replays/{route_key}` | 없음 | 연동 ([videoAssets.js](../frontend/src/features/live/api/videoAssets.js)) |
| 다시보기 조회수 | `POST` | `/api/video/replays/{route_key}/views` | 없음 | 연동 (첫 재생) |
| 영상 자산 조회·등록 | `GET`/`POST` | `/api/video/assets/{asset_id}`, `/api/video/assets` | 없음(내부 녹화 업로더 연동) | 백엔드·녹화 업로더 연동 |

---

## 4. Admin 서비스 (`backend/admin/`, `:8100`)

관리자 호스트(`admin.enshora.kro.kr`)에서 호출합니다([console.js](../frontend/src/features/admin/api/console.js), [analytics.js](../frontend/src/features/admin/api/analytics.js)).

| 기능 | 메서드 | 경로 | 인증 |
| --- | --- | --- | --- |
| 관리자 가입·로그인·확인 | `POST`/`GET` | `/api/admin/signup`, `/api/admin`, `/api/admin/me` | 가입 `X-Admin-Signup-Key` / `/me` Admin Bearer |
| 실시간 대시보드·목록 | `GET` | `/api/admin/dashboard`, `/api/admin/products`, `/api/admin/broadcasts`, `/api/admin/orders` | Admin Bearer |
| 진행 중 방송 지표 | `GET` | `/api/admin/broadcasts/realtime` | Admin Bearer |
| 파이프라인 개요 | `GET` | `/api/admin/pipeline/overview` | Admin Bearer |
| 보안 관제 | `GET` | `/api/admin/security/overview` | Admin Bearer |
| 파이프라인 상태·모니터 | `GET`/`POST`/`PATCH`/`DELETE` | `/api/admin/pipeline/status`, `/api/admin/pipeline/monitors*` | Admin Bearer |
| 통계 결과·리포트 | `GET`/`POST`/`PATCH`/`DELETE` | `/api/admin/analytics/results`, `/api/admin/analytics/reports*` | Admin Bearer |

- 헬스체크 엔드포인트(`/health`, `/api/health`, `/api/{admin,video,live}/health`)는 위 기능 표에서 제외했습니다.
