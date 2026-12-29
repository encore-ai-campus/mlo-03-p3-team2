# 06. 사용자 API 29개와 프론트엔드 연동 현황

`v2`의 `35c63b8` 기준으로 회원가입·로그인·내 정보·상품 검색·방송 검색은 화면에서 동작한다.
상품 상세는 **검색 결과에서 들어가면 실제 상품**, **방송 패널에서 들어가면 데모 상품**을 보여 준다.
실제 상품 상세에서 여는 회원 장바구니는 담기·조회·수량 변경·삭제가 연결되어 있다.
회원 장바구니에서 주문을 접수하고 주문 내역을 조회할 수 있다. 방송 화면의 실제 상품 담기는 후속 과제다.

| 상태 | 개수 | 판정 기준 |
| --- | ---: | --- |
| 연동 | 11 | 브라우저에서 해당 API의 성공 응답과 화면 반영을 확인했다. |
| 부분 연동 | 1 | 같은 기능이라도 화면 진입 경로에 따라 실제 API와 데모를 사용한다. |
| 불일치 | 4 | 화면이 다른 경로·통신 방식·작업을 요청해 해당 v2 API와 연결되지 않는다. |
| 미연동 | 13 | 프론트 코드에서 해당 API 호출을 찾지 못했다. 로컬 처리와 화면 미구현을 포함한다. |

[사용자 API 명세](../SPEC.md)와 로컬 OpenAPI에서 **HTTP 메서드와 경로의 조합**을 세었다.
헬스체크, 인증 별칭, 관리자 API는 제외했다. 라이브·숏클립·다시보기 목록은
`type` 값만 달라서 1개다. 상태는 화면 연동을 나타내며, 인증은 현재 서버의 요구 조건이다.

## 1. 로컬에서 확인한 결과

프론트 [공통 요청 함수](../frontend/src/shared/api.js)는 기본 경로 `/api`를 붙인다.
[Vite 설정](../frontend/vite.config.js)은 이를 `127.0.0.1:8000`으로 전달한다.
브라우저에서 본 결과와 백엔드에 직접 보낸 요청을 아래와 같이 구분했다.

| 확인 방법 | 동작 | 관찰 결과 |
| --- | --- | --- |
| 브라우저 · 격리된 인증 테스트 | 일반 회원 가입 → 로그인 → 새로고침 | 가입 201, 로그인 200, 내 정보 200. 새로고침 후 아이디 표시 유지 |
| 브라우저 · 홈 | 라이브·숏클립 목록 로드 | `GET /api/live/broadcasts`, `GET /api/temp/shorts` 모두 404. 화면에 데모 데이터가 남음 |
| 브라우저 · 검색 | `/search?q=크림` → 상품 카드 클릭 | 상품·방송 검색 각각 200. `/products/7`로 이동해 상품 상세 200 |
| 브라우저 · 방송 | `/live/101`의 상품 링크와 네트워크 확인 | `demo-` 상품 링크 3개. 채팅·시그널링 WebSocket 연결 시도. 방송 상세 REST 호출 없음 |
| 브라우저 · 상품 상세 | `/products/demo-101-1` 진입 | 데모 상품 표시. 해당 상품 상세 API 호출 없음 |
| 브라우저 · 비로그인 | 실제 상품 상세 → 담기 | 로그인 화면으로 이동. 로그인 후 상품 상세에서 다시 담을 수 있음 |
| 브라우저 · 회원 장바구니 | 수량 변경 → 새로고침 → 일부 및 전체 삭제 후 다시 조회 | PATCH·DELETE 200. GET으로 변경된 수량과 삭제 상태 확인. 마지막 상품 삭제 후 빈 상태 표시 |
| 브라우저 · 데모 장바구니 | 데모 상품 수량 변경·삭제 → 새로고침 | 브라우저 저장 상태 유지. 회원 장바구니 API 요청 0건 |
| API 직접 조회 | `GET /api/broadcasts?type=live&limit=1`에서 유형을 `clip`, `replay`로도 변경 | 세 유형 모두 200, 배열 반환. `GET /api/broadcasts/101`도 200 |
| API 직접 조회 | 토큰 없이 `GET /api/me`, `GET /api/cart`, `GET /api/orders` | 모두 401. 로그인 필수 경로의 정상 응답 |

조회는 로컬 개발 서버와 테스트 MariaDB를 사용했다. 가입·로그인·내 정보는
[통합 테스트의 메모리 SQLite 구성](../backend/user/tests/test_user_api.py)을 사용한
별도 FastAPI 인스턴스에 프론트를 연결해 확인했다. 회원 장바구니 연동은 테스트 MariaDB의
검증용 계정으로 확인했다. 나머지 상태는 라우터와 프론트 호출 코드를 대조했다.
실제 송출과 결제는 검증 범위에서 제외했다.

## 2. 기능별 현황표

모든 경로에 `/api`를 붙인다. **JWT**는 `Authorization: Bearer <token>`이 필요한 요청이다.
**없음**은 현재 인증 검사가 없다는 뜻이다. 상품 쓰기와 송출 권한 정책은 미확정이다.

### 회원 인증

| 번호 | 메서드 | 경로 | 기능 | 인증 | 상태 | 화면 동작 |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | POST | `/signup` | 회원가입 | 없음 | 연동 | 201 후 로그인 화면 이동 |
| 2 | POST | `/login` | 로그인 | 없음 | 연동 | 토큰·만료 시각·회원 정보 저장 |
| 3 | GET | `/me` | 내 정보 | JWT | 연동 | 저장한 토큰으로 세션 재확인 |

[인증 라우터](../backend/user/auth/router.py) · [인증 요청](../frontend/src/features/auth/api/auth.js) · [세션 처리](../frontend/src/features/auth/hooks/useSession.js)

### 카탈로그와 채널

| 번호 | 메서드 | 경로 | 기능 | 인증 | 상태 | 화면 동작 |
| ---: | --- | --- | --- | --- | --- | --- |
| 4 | GET | `/categories` | 카테고리 | 없음 | 미연동 | 홈 필터에 데모 목록 사용 |
| 5 | GET | `/popular-keywords` | 인기 검색어 | 없음 | 미연동 | 검색창에 데모 키워드 사용 |
| 6 | GET | `/channels/{channel_id}` | 채널 상세 | 없음 | 미연동 | 채널 데이터는 화면 내부에서 조회 |
| 7 | POST | `/channels/{channel_id}/follow` | 팔로우 | JWT | 미연동 | 팔로우 요청 없음 |
| 8 | DELETE | `/channels/{channel_id}/follow` | 팔로우 취소 | JWT | 미연동 | 취소 요청 없음 |

[카탈로그 라우터](../backend/user/catalog/router.py) · [채널 응답](../backend/user/catalog/schemas.py) · [화면 데이터](../frontend/src/features/live/data/broadcastCatalog.js)

### 방송

| 번호 | 메서드 | 경로 | 기능 | 인증 | 상태 | 화면 동작 |
| ---: | --- | --- | --- | --- | --- | --- |
| 9 | GET | `/broadcasts` | 방송 목록 | 없음 | 불일치 | 라이브·숏클립 구 경로 404, 다시보기는 데모 |
| 10 | GET | `/broadcasts/{route_key}` | 방송 상세 | 없음 | 미연동 | 화면 내부 목록에서 방송을 찾음 |
| 11 | POST | `/broadcasts/{route_key}/likes` | 좋아요 누적 | JWT | 미연동 | 메모리에서 증가하고 다른 시청자 반응도 모의 생성 |
| 12 | GET | `/live/broadcasts/search` | 방송 검색 | 없음 | 연동 | 검색 결과 표시, 다음 페이지에 `after_id` 사용 |

[방송 라우터](../backend/user/broadcast/router.py) · [라이브 요청](../frontend/src/features/live/api/liveBroadcasts.js) · [숏클립 요청](../frontend/src/features/live/api/tempShorts.js) · [방송 화면](../frontend/src/pages/LivePage.vue) · [좋아요](../frontend/src/features/live/hooks/useLikes.js)

### 상품

| 번호 | 메서드 | 경로 | 기능 | 인증 | 상태 | 화면 동작 |
| ---: | --- | --- | --- | --- | --- | --- |
| 13 | GET | `/products` | 상품 목록 | 없음 | 미연동 | 검색 화면은 별도 검색 API 사용 |
| 14 | GET | `/products/search` | 상품 검색 | 없음 | 연동 | `q`, `limit=20`으로 첫 페이지와 전체 건수 표시 |
| 15 | GET | `/products/{product_id}` | 상품 상세 | 없음 | 부분 연동 | 숫자 ID는 API, 방송의 `demo-` 링크는 로컬 데이터 |
| 16 | POST | `/products` | 상품 등록 | 없음 | 미연동 | 등록 화면 호출 없음. 쓰기 권한 결정 필요 |
| 17 | PUT | `/products/{product_id}` | 상품 수정 | 없음 | 미연동 | 수정 화면 호출 없음. 쓰기 권한 결정 필요 |

[상품 라우터](../backend/user/product/router.py) · [검색·상품 요청](../frontend/src/features/live/api/catalog.js) · [방송 상품 링크](../frontend/src/features/live/components/BroadcastPanel.vue) · [상품 상세](../frontend/src/pages/ProductDetailPage.vue)

### 채팅

| 번호 | 메서드 | 경로 | 기능 | 인증 | 상태 | 화면 동작 |
| ---: | --- | --- | --- | --- | --- | --- |
| 18 | GET | `/broadcasts/{route_key}/chat` | 최근 60개 조회 | 없음 | 불일치 | WebSocket 메시지 수신 대기 |
| 19 | POST | `/broadcasts/{route_key}/chat` | 메시지 등록 | JWT | 불일치 | WebSocket으로 인증 후 본문 전송 시도 |

[채팅 라우터](../backend/user/chat/router.py) · [메시지 저장·조회](../backend/user/chat/repository.py) · [채팅 소켓](../frontend/src/features/chat/api/chatSocket.js)

### 장바구니와 주문

| 번호 | 메서드 | 경로 | 기능 | 인증 | 상태 | 화면 동작 |
| ---: | --- | --- | --- | --- | --- | --- |
| 20 | GET | `/cart` | 장바구니 조회 | JWT | 연동 | 실제 상품 상세에서 회원 장바구니를 열면 서버 상태 복원 |
| 21 | POST | `/cart/items` | 상품 담기 | JWT | 연동 | 실제 상품 상세에서 ID와 수량 전송. 방송 데모는 로컬 저장 유지 |
| 22 | PATCH | `/cart/items/{product_id}` | 수량 변경 | JWT | 연동 | 회원 장바구니에서 변경 후 수량과 금액을 서버 응답으로 갱신 |
| 23 | DELETE | `/cart/items/{product_id}` | 상품 삭제 | JWT | 연동 | 회원 장바구니에서 삭제 후 목록과 합계를 갱신 |
| 24 | POST | `/orders` | 주문 접수 | JWT | 연동 | 회원 장바구니 전체를 접수하고 주문번호·최종 금액 표시 후 장바구니 조회 |
| 25 | GET | `/orders` | 주문 내역 | JWT | 연동 | `/orders`에서 로그인한 회원의 주문 상태·금액·상품을 최신순으로 표시 |

주문 시나리오는 격리 SQLite와 Chromium으로 확인했다. [주문 연동 검증](changes/015-member-cart-orders/REVIEW.md)

[커머스 라우터](../backend/user/commerce/router.py) · [금액·주문 처리](../backend/user/commerce/repository.py) · [장바구니 상태](../frontend/src/features/live/hooks/useShop.js) · [주문 버튼](../frontend/src/features/live/components/CartDrawer.vue)

### 스튜디오

| 번호 | 메서드 | 경로 | 기능 | 인증 | 상태 | 화면 동작 |
| ---: | --- | --- | --- | --- | --- | --- |
| 26 | GET | `/studio/broadcasts` | 송출 대상 조회 | 없음 | 미연동 | 기존 방송 목록을 요청하지 않음 |
| 27 | POST | `/studio/{route_key}/sessions/start` | 기존 방송 세션 시작 | 없음 | 불일치 | 제목을 입력해 새 방송 생성을 요청 |
| 28 | PATCH | `/studio/sessions/{session_id}` | 세션 갱신 | 없음 | 미연동 | 음소거·최대 연결 수를 세션 API에 보내지 않음 |
| 29 | POST | `/studio/sessions/{session_id}/end` | 세션 종료 | 없음 | 미연동 | 세션 종료 API 호출 없음 |

[스튜디오 라우터](../backend/user/studio/router.py) · [세션 응답](../backend/user/studio/schemas.py) · [송출 화면](../frontend/src/features/live/components/BroadcastStudio.vue) · [시그널링](../frontend/src/features/live/api/signaling.js)

## 3. 불일치 해소 순서와 완료 기준

### 먼저 방송 목록에서 상품 상세까지 연결한다 (9·10·15)

1. **목록 경로와 응답 형태**를 함께 수정한다. 라이브는 `GET /api/broadcasts?type=live`,
   숏클립은 `type=clip`, 다시보기는 `type=replay`를 사용한다. 목록은 배열을 바로 반환한다.
   기존 라이브 함수는 `data.items`를 검사하므로 경로만 바꾸면 성공 응답도 오류로 처리한다.
   **방송 검색**은 기존 `/api/live/broadcasts/search`가 유효하고 `items`가 있는 객체를 반환한다.
2. **필드의 의미**를 확인한다. 기존 숏클립의 `shuffle`은 v2 목록의 지원 파라미터에 없다.
   `channel_name`, `product_name` 대신 `channel.name`, `representative_product.name`을 읽고
   대표 상품이 없는 경우를 처리한다. 누적 조회수 `view_count`와 동시 시청자 수 `viewer_count`는
   서로 다른 지표이므로 화면에 필요한 수치를 정한다.
3. **식별자**를 유지한다. 방송 URL과 상세 조회에는 `route_key`, 장바구니의
   `source_broadcast_id`에는 방송의 숫자 `id`, 상품 링크에는 상세 응답의 `products[].id`를 쓴다.
   현재 방송 패널이 만드는 `demo-{routeId}-{순번}` 링크는 상품 상세 API를 건너뛴다.
4. **상품 표시**를 확인한다. 실제 상품의 품절은 `stock_qty`로 판단해야 한다.
   현재 상세 화면은 데모의 `stock`만 검사하고, 채널명 위치에 `broadcast_title`을 사용한다.
   채널명은 `channel_id`로 조회할지 응답에 포함할지 정한다.

완료 기준은 홈에서 연 방송과 직접 주소로 연 방송의 상품이 일치하고, 상품 클릭 시
`GET /api/products/{product_id}`가 200을 반환하는 것이다. 목록 로딩·빈 결과·오류를 구분하고
오류가 발생했을 때 데모 카드로 대체하지 않는다.

### 회원 장바구니와 주문을 연결한다 (20~25)

20~23번은 연결했다. 테스트 DB에서 담기·조회·수량 변경·삭제 요청이 모두 200을 반환했다.
새로고침 후 다시 열어 서버에 저장된 수량과 삭제 상태를 확인했다. 다른 회원에게는 해당
장바구니가 표시되지 않는다. 주문은 후속 연동 범위다.

- 담기 요청에는 `product_id`, `quantity`(1~99), 선택 항목 `source_broadcast_id`를 전송한다.
  현재 로컬 키는 담는 화면에 따라 다르다. 서버에서는 같은 장바구니의 동일 상품을 한 행으로 합친다.
- 로그인 후 장바구니를 서버에서 읽고 변경 응답의 `line_total`, `subtotal`, `shipping_fee`,
  `total_amount`를 표시한다. 비회원 항목을 로그인 시 합칠지는 기획과 정한다.
- 주문 성공 시 `201`과 주문 내역, 빈 장바구니를 확인한다. 실패 시 기존 항목을 유지한다.
  현재 백엔드는 주문 당시 상품명·가격·할인율을 저장한다. 재고 확인·차감 시점은 별도 결정이 필요하다.

완료 기준은 새로고침 후에도 회원별 수량·금액이 유지되고, 주문 성공 후 내역과 장바구니가
함께 갱신되는 것이다. 현재 범위는 주문 저장까지다.

### 역할별로 결정할 사항

| 관련 번호 | 협업 범위 | 결정하거나 확인할 내용 |
| --- | --- | --- |
| 4~8, 11 | 사용자 API·프론트 | 카테고리·검색어를 서버 순서대로 표시한다. 채널 응답의 `follower_count` 외에 본인의 팔로우 상태를 제공할 방법과 좋아요 응답 `like_count` 반영 방식을 정한다. |
| 13, 16~17 | 사용자 API·관리자 | 전체 목록을 사용할 화면과 등록·수정 권한을 정한다. 권한 적용 후 비로그인·권한 부족·허용 계정을 각각 검증한다. |
| 18~19 | 사용자 API·라이브·프론트 | 화면은 `/api/live/broadcasts/{key}/chat` 소켓을 연다. REST 이력과 실시간 수신을 함께 쓸지, 인증·저장·중복 제거를 어디서 처리할지 정한다. |
| 26~29 | 라이브·사용자 API·프론트 | 현재 화면은 `POST /api/live/broadcasts`로 제목을 보내고 `id`와 `publisher_key`를 기대한다. v2 세션 시작에는 기존 방송 키가 필요하고 응답에 송출 키가 없다. 방송 생성, 송출 인증, 시그널링, 종료 절차를 각각 정의한다. |

관리자 화면이 호출하는 `/api/admin/signup`, `/api/admin`, `/api/admin/me`는 별도 범위다.
현재 [관리자 서비스](../backend/admin/main.py)는 헬스체크만 제공한다.
일반 회원 인증 성공으로 관리자 인증 상태를 판단할 수 없다.

## 4. 로컬에서 다시 확인하는 방법

1. [백엔드 실행 안내](../backend/README.md)에 따라 테스트 DB를 지정하고 `backend/`에서
   `python -m uvicorn user.main:app --reload --port 8000`을 실행한다.
   [Swagger](http://127.0.0.1:8000/docs)에서 경로와 필드를 확인한다.
2. `frontend/`에서 최초에 `npm ci`를 실행하고 `npm run dev`로 시작한다.
   [로컬 홈](http://127.0.0.1:5173/)에서 개발자 도구의 **Network**를 열고 **Preserve log**를 켠다.
   HTTP는 **Fetch/XHR**, 채팅과 시그널링은 **WS**로 확인한다.
3. 홈 새로고침 → ‘크림’ 검색 → 상품 클릭 → 장바구니 담기 → 주문 버튼 순서로 확인한다.
   [방송 화면](http://127.0.0.1:5173/live/101)에서도 상품을 열어 검색에서 연 경우와 비교한다.
   상품 ID와 검색 결과 수는 테스트 데이터에 따라 달라질 수 있다.
4. 테스트 계정으로 로그인해 새로고침 시 `GET /api/me`의 200과 화면의 아이디가 모두 유지되는지 본다.
   요청을 기록할 때는 메서드·경로·상태 코드·화면 결과만 남긴다.
5. 변경 후 [API 통합 테스트](../backend/user/tests/test_user_api.py)와 화면을 다시 확인한다.
   해당 행의 상태와 상단 집계를 함께 갱신하고, 계약이 바뀌면 [SPEC.md](../SPEC.md)에 반영한다.
