# #119 관리자 상품 관리 — API·DB 계약 초안

상태 **사용자 범위 확정·팀 검토 요청** · **API·DB 상세는 제안** · [INTENT](INTENT.md) · [이슈 #119](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/119)

현재 v2 SQL은 상품과 방송-상품 연결을 단일 enshora DB에 둔다. user 상품 API는 등록·목록·검색·상세와 PUT 수정을 제공하고, 수정 입력에 stock_qty가 포함된다. 상품 테이블에는 비활성 상태 필드가 없다. 아래 PATCH·목록 필터·서비스 경계는 이 현재 동작을 바꾸는 제안이며, DDL은 확정 전이다.

## API 계약 제안

관리자 화면은 admin.enshora.kro.kr에서 호출한다. 경로의 기본 접두어는 아직 정하지 않는다. /api/admin/...과 /api/...를 후보로 두고 도메인·프록시 규칙을 백엔드와 확정한다. 아래 경로는 접두어 뒤의 논리 경로다.

| 동작 | 논리 경로 | 화면이 보내는 값 → 받는 값 |
|---|---|---|
| 로그인·권한 확인 | POST /auth/login, GET /auth/me | 로그인 ID·비밀번호 → 관리자 세션. 세션 조회 → admin_id, login_id, role |
| 채널·방송 선택 | GET /channels, GET /live/broadcasts | 검색·상태 조건 → 채널 ID·이름, 방송 ID·제목·상태 |
| 상품 등록 | POST /products | product_key, channel_id, name, image_url, list_price, discount_rate, stock_qty, is_free_shipping → id, sale_price, stock_qty, is_active |
| 상품 목록 | GET /products?q=검색어&channel_id=1&is_active=true | 이름 또는 상품 코드 검색, 채널·상태 필터, 페이지 조건 → items, next_after_id. 행에는 id, 코드, 이름, 채널, 판매가, 재고, 상태 |
| 상품 상세 | GET /products/{product_id} | 상품 ID → 수정 가능한 정보와 현재 재고·상태 |
| 상품 부분 수정·비활성화 | PATCH /products/{product_id} | name, image_url, list_price, discount_rate, is_free_shipping, is_active 중 변경값 → 변경 결과. stock_qty는 받지 않음 |
| 방송 생성 | POST /live/broadcasts | channel_id, category_id, title, scheduled_at 후보 → 방송 ID·키·상태 |
| 기존 상품 방송 연결 | POST /live/broadcasts/{broadcast_id}/products | product_id와 선택 display_order → 연결 ID·노출 순서. display_order가 없으면 live가 다음 순서를 배정하는 안 |

등록 성공 후 목록으로 이동하고 방금 등록한 상품을 확인한다. 목록에서 기존 상품을 선택해 방송을 고르면 상품을 다시 만들지 않고 해당 상품 ID로 연결한다.

### 상품 수정·비활성화

- 일반 수정은 부분 수정 PATCH로 제안한다. stock_qty를 폼·요청에서 제외하고, 서버도 기존 재고를 보존한다. 요청에 stock_qty가 들어오면 422로 알려주는 안이다.
- 판매 중지는 DELETE로 행을 지우지 않고 PATCH에서 is_active=false로 처리한다. 행과 상품 ID, 주문·방송 연결 이력은 보존한다. 활성/비활성 필터로 운영자가 상태를 찾게 한다.
- 다시 활성화는 같은 PATCH에서 is_active=true로 복구하는 안이다. 재고는 변경하지 않는다.
- 비활성 상품은 새 방송 연결·장바구니·주문에서 거부하고 고객 검색·목록에서는 숨기는 안이다. 이미 연결된 진행 중 방송에서 즉시 숨길지, 먼저 live에서 연결을 해제하게 할지는 백엔드·기획이 확정해야 한다.

### 방송 연결 재시도

- 연결 요청이 실패해도 저장된 상품 ID를 유지하고 연결만 재시도한다.
- 같은 방송·상품 재요청은 기존 연결을 반환한다. 요청에 display_order가 있으면 같은 상품의 순서 변경은 허용하고, 다른 상품이 그 순서를 사용 중이면 409를 반환하는 안이다.
- 1차 화면에는 수동 순서 편집이 없으므로 프론트는 display_order를 보내지 않고 live가 다음 순서를 배정하는 방식을 권장한다. 기존 이슈 댓글의 display_order 필드와 이 동작을 백엔드가 맞춰야 한다.

## 인증·오류 제안

관리자 브라우저 토큰을 user/live에 그대로 전달하지 않고, admin이 대상 서비스별 짧은 만료 위임 토큰을 발급하는 안이다. 후보 클레임은 iss=admin, aud=user 또는 live, sub=admin:{admin_account_id}, scope, iat, exp, jti다. 5분 만료와 admin 개인키·대상 서비스 공개키 검증은 제안값이며 키 관리, 서명 알고리즘, 회전은 백엔드·인프라가 확정한다.

프로젝트 공통 오류 형식은 {"error":{"code":"...","message":"..."}}다.

| 상태 | 화면 처리 제안 |
|---|---|
| 401 | 관리자 로그인 만료 안내 후 재로그인 |
| 403 | 권한 없음 안내 |
| 404 | 채널·상품·방송을 찾을 수 없음 |
| 409 | 상품 코드 중복, 비활성 상품 연결, 노출 순서 충돌 등 업무 충돌 |
| 422 | 필드별 입력 오류. 기존 입력값 유지 |
| 503 | user/live 호출 실패. 상품 저장 성공 뒤 연결 실패면 상품 ID를 보존하고 연결만 재시도 |

상품 등록 재전송으로 중복 행이 생기지 않도록 Idempotency-Key를 사용하는 안이다. 이미 사용된 product_key에는 409 PRODUCT_KEY_ALREADY_EXISTS를 반환한다.

## DB 경계 제안

| 원본 데이터 | 소유 서비스 | 주요 테이블 제안 |
|---|---|---|
| 관리자 계정·권한 | admin | admin_accounts |
| 회원·채널·상품·재고 | user | users, channels, products |
| 방송·상품 연결 | live | broadcasts, broadcast_products |
| 다시보기·쇼츠 | video | live_videos, short_videos |

- user가 상품과 재고의 원본을 관리한다. live는 상품 ID와 연결 순서만 소유한다. 서비스 DB가 분리되면 live는 user DB의 상품 테이블을 직접 조회하지 않고 API로 상품의 존재·활성 상태를 검증한다.
- 현재 v2 products에 is_active를 추가하는 안이다. 상품 ID는 유지하며 기존 주문·장바구니의 외래 키를 보존한다. 정확한 컬럼·인덱스·이관 SQL은 서비스별 DB 경계가 합의된 뒤 설계한다.
- 현재 v2의 broadcast_products는 products와 같은 DB에 있고 DB 외래 키가 있다. live DB로 옮길 때는 이 FK를 서비스 간 API 검증으로 대체해야 한다.
- 고객 검색·상품 상세에서 방송 정보를 읽는 경로는 별도 합의가 필요하다. 처음부터 이벤트 조회본을 전제로 하지 말고, API 조합으로 기존 응답을 유지할 수 있는지 측정한 뒤 조회본·이벤트를 결정한다. 이 설계는 #122와 맞춘다.

## 인수 조건

- **AC-01** 관리자 권한이 없는 사용자는 상품 생성·수정·비활성화를 할 수 없다.
- **AC-02** 초기 재고는 0 이상을 저장하고, 일반 수정은 기존 재고를 유지한다.
- **AC-03** 등록 성공 뒤 목록에서 상품을 확인하고, 상품명·코드 검색과 채널 필터를 함께 사용할 수 있다.
- **AC-04** 이미 저장된 상품을 골라 방송에 연결한다. 연결 재시도는 새 상품을 만들지 않는다.
- **AC-05** 비활성화 후에도 상품 행·ID·주문 이력은 남는다. 새 연결과 주문 차단, 기존 진행 방송의 표시 규칙은 구현 전 확정한다.
- **AC-06** 서비스 DB 전환 후 기존 회원 검색·상품 상세·장바구니 흐름의 상품 ID와 응답을 보존한다.
