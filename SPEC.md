# SPEC.md — Enshora 시스템 명세 (`main` 기준선)

> **이 문서의 역할**: [INTENT.md](INTENT.md)의 목표를 **현재 실제 코드(`main`)**와 **앞으로 옮겨갈 목표 아키텍처**로 나누어 명확히 정의하는 기술 기준서입니다.
>
> - **관리 주체**: 총괄(테크리드) · 백엔드 담당자
> - **갱신 시점**: API 계약·DB 스키마·서비스 경계가 바뀔 때 해당 담당자가 함께 갱신
> - **핵심 원칙**: 코드에 **실제로 구현된 것**과 **아직 계획·스타터 상태인 것**을 절대 섞어 쓰지 않습니다.
> - **상태 표기**: `구현`(코드 존재) · `연동`(프론트↔백엔드 실제 연결 확인) · `목업`(브라우저 임시 데이터) · `스타터`(헬스체크만 존재) · `계획`(미구현)

---

## 1. 기준 버전과 출발점

- **기준 브랜치** — `main`. 이용자·관리자 웹과 4개 백엔드는 운영 환경에 배포해 개발·검증 중입니다. 개별 기능의 검증 결과는 [개별 변경 기록](docs/changes/)을 참고하세요.
- **서비스별 DB 기준선**: 4개 서비스가 각각 독립 논리 DB 스키마를 관리합니다(`enshora_user`: [003_user_schema.sql](backend/user/sql/003_user_schema.sql) 원본 9개 + 방송 조회본 2개, `enshora_live`: [001_schema.sql](backend/live/sql/001_schema.sql), `enshora_video`: [001_schema.sql](backend/video/sql/001_schema.sql), `enshora_admin`: [backend/admin/sql/](backend/admin/sql/)). [001_schema.sql](backend/user/sql/001_schema.sql)은 과거 공용 `enshora` DB 호환 테스트 기준입니다.
- **레거시(`v1`) 종료 선언**: 과거 `v1`의 6테이블 구조(`live_products`, `live_broadcasts`, `live_videos`, `short_videos`)와 `v1` 기반 이관 스크립트([scripts/db/002_migrate_legacy_enshora.sql](scripts/db/002_migrate_legacy_enshora.sql))는 **더 이상 기준이 아닙니다**.

---

## 2. 현재 구현 vs 목표 아키텍처 대조표

| 영역 | 현재 `main` 실제 상태 | 상태 | 목표 아키텍처 |
| --- | --- | :---: | --- |
| 이용자 핵심 API (`user:8000`) | 회원·카탈로그·상품·장바구니·주문 API와 방송 조회본 ([application.py](backend/user/application.py)) | `구현` · 배포 완료 | `enshora_user` 및 소비자 연동 안정화 |
| 관리자 API (`admin:8100`) | 독립 관리자 인증·목록 조회본, User v2 상품·주문과 Live v1 반응의 Kafka 대시보드 투영, 파이프라인·통계·보안 API ([admin/main.py](backend/admin/main.py), [admin/realtime/](backend/admin/realtime/)) | `구현` · 배포 완료 | `enshora_admin` DB와 Kafka worker 운영 연동 |
| 영상 API (`video:8200`) | `enshora_video` 독립 DB + 7개 API(`/api/video/clips`, `/replays`, `/replays/{route_key}/views`, `/assets`) + Kafka 방송 조회본 워커 ([video/application.py](backend/video/application.py)) | `구현` · 배포 완료 | HAProxy `/api/video/*` 라우팅·워커 상시 운영 |
| 라이브 API (`live:8000`) | 방송·방송 조회·시청 기록·좋아요·채팅·스튜디오·녹화 업로더(MinIO→Video 등록) 독립 API, 전용 DB·CDC 실서버 검증 ([live/application.py](backend/live/application.py)) | `구현` · 배포 완료 | 라이브 송출·시청 안정화 |
| 프론트엔드 (`frontend/`) | Vue 3 SPA 구현. 이용자(`/live`·`/shorts`·`/replays`·`/orders`) 및 관리자 호스트(`admin.enshora.kro.kr`) 실 API 연동 코드 반영(목업 제거) | `구현` · 배포 완료 | 운영 환경 전 화면 회귀 검증 완료 |
| RDB (MariaDB 10.11) | 4개 서비스(`user`·`admin`·`video`·`live`) 전용 스키마 구현 | `구현` · 배포 완료 | DB별 최소 권한 계정과 CDC 소스 운영 정착 |
| 상품 검색·상세 | [User 저장소](backend/user/product/repository.py)에서 MariaDB로 검색·상세 조회. Kafka CDC로 검색 색인과 상세 문서 동기화 | `구현` | 검색은 Elasticsearch, 상세는 MongoDB로 전환. MariaDB 대체 조회 정책은 미정 |
| 실시간 영상 | 관리자 송출(WHIP)과 이용자 시청(WHEP)을 MediaMTX로 연결 ([011](docs/changes/011-live-webrtc-lan/REVIEW.md)), 종료 방송 자동 녹화·다시보기 등록 ([022](docs/changes/022-live-recording-replay/REVIEW.md)), 방송별 녹화 끄기 ([060](docs/changes/060-broadcast-recording-option/REVIEW.md)) | `연동` · 배포 완료 (내부망 전용) | 녹화·다시보기 안정화 |
| 실시간 채팅 | Live REST·WebSocket과 관리자 공지 전송·내리기 구현 ([021](docs/changes/021-admin-chat-notice/REVIEW.md)) | `구현` · 배포 완료 | 운영 모니터링 강화 |
| 데이터 파이프라인 | Debezium MariaDB CDC + Kafka Connect MongoDB/ES 9.6 Sink 연동 ([10-kafka-sink-plugins.sh](infra/vm-bootstrap/10-kafka-sink-plugins.sh)), Spark Bronze/Silver/Gold 구현 ([단계별 폴더](pipeline/README.md#단계별-폴더)), 예약 실행 ([pipeline/script/](pipeline/script/README.md)) | `구현` · 운영 적재 확인 | 관리자 화면 수치 확인 |
| 크롤러 | 식품 카테고리 상품은 User API, 이미지는 MinIO. 미완료 상품 배치를 로컬에 기록 ([scripts/crawlers/](scripts/crawlers/README.md)) | `구현` | 내부 라우팅·CDC 운영 검증 |
| 배포 (CI/CD) | HAProxy + Nginx/FastAPI Blue/Green + 5개 서비스별 Jenkins 파이프라인 (`backend`·`frontend`·`admin`·`video`·`live`) | `구현` | 온프레미스 배포 안정화 |

---

## 3. 서비스 경계와 배포 위치

| 서비스 폴더 | 기본 포트 | 배포 서버 | 현재 상태 | 향후 담당 범위 |
| --- | :---: | --- | --- | --- |
| `backend/user/` | `8000` | `fastapi-01` / `fastapi-02` (Blue/Green) | 전용 DB·핵심 API 배포 완료 | 회원 인증, 카탈로그, 상품 조회·검색, 장바구니·주문 |
| `backend/admin/` | `8100` | `fastapi-01` / `fastapi-02` (독립 `.venv`) | 관리자 API 배포 완료 | 관리자 인증·권한, 상품·방송 관리, 대시보드 집계 |
| `backend/video/` | `8200` | `fastapi-01` / `fastapi-02` (독립 `.venv`) | `enshora_video` 독립 DB + 7개 API · Kafka CDC E2E 완료 | 숏클립·다시보기 메타데이터 및 재생 목록 |
| `backend/live/` | `8000` | `mediamtx-01`(`.173`) | 배포 완료 · 쓰기 전환 완료 ([010](docs/changes/010-live-write-cutover/REVIEW.md)), 스튜디오 세션·MediaMTX 연동 완료 ([011](docs/changes/011-live-webrtc-lan/REVIEW.md)) | 방송 상태·MediaMTX 연동, 채팅 |

- [HAProxy 설정](infra/haproxy/haproxy.cfg)은 `/api/admin`과 그 하위 경로를 관리자 슬롯으로, `/api/video`와 그 하위 경로를 영상 슬롯으로 보냅니다. `/api/live/*`와 기존 방송·스튜디오 조회 경로는 Live로 전달합니다. 기존 좋아요·채팅·스튜디오 쓰기 경로에는 410을 반환하고, 나머지 공개 API는 이용자 슬롯으로 전달합니다. 내부 크롤러 포트 `8443`은 User·Live 내부 경로만 전달합니다. 운영에 관리자 경로를 활성화하려면 `admin.map`과 배포 슬롯을 준비해야 합니다. [관리자 배포 절차](infra/jenkins/README.md)

---

## 4. `backend/user/` 공개 API

상세 필드 스키마는 각 도메인의 `schemas.py`와 FastAPI OpenAPI(`/docs`)를 단일 출처로 삼습니다.

| 도메인 | 라우터 파일 | 구현된 엔드포인트 |
| --- | --- | --- |
| 인증 | `backend/user/auth/router.py` | `POST /api/signup`, `POST /api/login`, `GET /api/me` |
| 카탈로그 | `backend/user/catalog/router.py` | `GET /api/categories`, `GET /api/popular-keywords`, `POST /api/search-events` |
| 상품 | `backend/user/product/router.py` | `GET /api/products`, `GET /api/products/search`, `GET /api/products/{product_id}`, `POST /api/products`, `PUT /api/products/{product_id}`, `POST /api/product-views` |
| 커머스 | `backend/user/commerce/router.py` | `GET /api/cart`, `POST /api/cart/items`, `PATCH/DELETE /api/cart/items/{product_id}`, `GET/POST /api/orders`, `POST /api/orders/test-payments`, `POST /api/orders/{order_id}/cancellations`, `POST /api/orders/{order_id}/refunds` |

- [배송비](backend/user/commerce/repository.py)는 유료 배송 상품이 있고 상품 소계가 30,000원 미만이면 3,000원입니다. 결제 금액은 소계와 배송비의 합입니다.
- 회원 테스트 결제는 `TEST_PAYMENT_ENABLED=true`일 때 `{request_id, total_amount}`를 받습니다. 서버가 장바구니 금액과 최신 재고를 확인하고 재고 차감, 주문·품목 저장, `paid`·`paid_at` 기록, 장바구니 비우기를 한 트랜잭션으로 처리합니다. 같은 회원의 동일 요청 ID와 금액으로 재시도하면 기존 주문을 반환합니다.
- 회원은 본인의 `pending` 주문 전체를 취소하거나 `paid` 테스트 주문 전체를 환불할 수 있습니다. 주문 응답은 `payment_kind`, `paid_at`, `cancelled_at`, `refunded_at`을 제공하고 시각은 UTC입니다. 환불 후에도 `paid_at`을 보존합니다.
- 결제 대기 주문 생성과 취소는 재고를 유지합니다. 테스트 결제로 차감한 수량은 해당 주문의 첫 전액 환불에서만 복구합니다. 기존 DB에는 [008_order_stock_deduction.sql](backend/user/sql/008_order_stock_deduction.sql)을 User API 배포 전에 적용합니다. 기존 주문의 차감 기록은 기본값 `0`입니다.
- 비회원도 `POST /api/product-views`에 `{view_id, product_id, broadcast_id}`를 보내 방송별 조회를 기록할 수 있습니다. 방송 화면의 상품 링크로 상세를 열면 프론트가 이 API를 호출하며, 네트워크 재시도는 같은 조회 UUID를 사용합니다. 기존 상품 상세 GET에는 기록을 추가하지 않았습니다.
- 검색창 제출·인기 검색어 선택 시 `POST /api/search-events`에 `{event_id, keyword}`를 보냅니다. 비회원도 호출할 수 있으며, 정규화된 검색어 1~80자와 UUID를 받습니다. Kafka 발행 확인 시 `204`, 입력 오류는 `422`, 발행 실패는 `503 SEARCH_EVENT_UNAVAILABLE`입니다. 수집을 끄면 유효한 요청에 `204`를 반환합니다.
- 매시 0분·30분 회차의 방송 Gold 성공 후 Spark가 검색 이벤트를 HDFS Bronze에 적재하고 종료합니다. 적재에 성공하면 검색 Gold가 같은 기준 시각의 직전 24시간 데이터를 이벤트 ID로 중복 제거해 상위 8개를 `enshora_user.popular_keywords`에 반영합니다. [검색 배치 계획](docs/changes/089-popular-keyword-batch/PLAN.md)
- 장바구니의 결제 버튼은 테스트 결제 API를 호출합니다. 성공하면 장바구니를 다시 조회하고 완료 화면에 주문 스냅샷과 `배송 준비 중`을 표시합니다. 취소는 주문 내역에서 합니다. `pending`은 취소 API, `paid` 테스트 주문은 환불 API를 호출하고 응답의 상태와 처리 시각을 표시합니다. 배송 상태는 저장하지 않으며 `paid`를 `배송 준비 중`으로 표시합니다.
- 기존 DB는 [007_user_dashboard_metrics.sql](backend/user/sql/007_user_dashboard_metrics.sql)을 API 배포 전에 적용합니다. 운영 User 커넥터가 상품 조회 CDC를 `enshora.catalog.product-view.v2`에 발행합니다. [Spark Gold](pipeline/gold/gold_batch.py)가 방송별 조회 수를 집계합니다. 과거 데이터는 백필하지 않습니다. [운영 검증](docs/changes/044-user-product-view-cdc/REVIEW.md)

- 채널 제거 2단계의 User 상품 API는 `POST /api/products`, `PUT /api/products/{product_id}`의 요청 계약에서 `channel_id`를 제거했습니다. 신규 상품은 채널 없이 저장하고, 기존 상품 수정은 채널 컬럼을 갱신하지 않습니다.
- 상품 응답에는 `channel_id`가 없고 장바구니 항목에는 `channel_name`이 없습니다.
- `GET /api/products?category=<코드>`는 선택한 카테고리 상품을 기존 커서 방식으로 반환합니다. 상세 응답에는 `category_code`와 `category_name`이 포함되며, 관련 상품은 같은 카테고리에서 최대 8개를 고릅니다. 분류되지 않은 상품의 상세에는 두 필드가 null이고 관련 상품이 비어 있습니다.
- `GET /api/products/search`는 상품명 검색어 `q`와 선택 값 `category`(카테고리 코드), `after_id`, `limit`, `offset`을 받아 ID 오름차순으로 `{items, next_after_id, total_count}`를 반환합니다. `after_id`, `limit`, `offset`의 기본값은 각각 0, 20, 0입니다. `offset`은 `after_id` 뒤의 결과에서 건너뛸 개수이며, `total_count`는 검색어와 카테고리에 맞는 전체 건수입니다.
- 관리자 상품 등록·수정은 선택 필드 `category_id`를 받습니다. 수정에서 생략하면 기존 분류를 보존하고, 명시적 null을 보내면 분류를 해제합니다. 없는 ID는 `422 INVALID_CATEGORY`를 반환합니다. 기존 User DB에는 [카테고리 컬럼 마이그레이션](backend/user/sql/006_add_product_category.sql)을 API 배포 전에 적용합니다.

---

### 4.1. Live 독립 API 계약 ([005 Phase 2](docs/changes/005-msa-live-service/PLAN.md))

- Live 서버에서 `/health`, `/api/health`, `/api/live/health`로 상태를 확인합니다. 쓰기 인계 전에는 기본값 `DB_READ_ONLY=true`로 API 쓰기 요청에 503을 반환합니다.
- `GET /api/live/broadcasts`는 `type`(기본 `live`)·`category`·`featured`·`limit`·`offset`을 받아 `{items}`를 반환합니다. 방송 유형 기준으로 조회합니다. 진행 중인 방송은 `started_at`이 있고 `ended_at`이 없는 방송입니다. 영상이 잠시 끊겨도 값은 바뀌지 않습니다. `viewer_count`는 채팅 연결로 센 동시 시청자 수이며 관리자 화면은 제외합니다. `is_live=true`(기본 `false`)면 진행 중인 방송만 반환하고 상시 반복 영상은 제외하며, 홈은 이 값을 사용합니다.
- Live는 1초 동안 시청자 연결 변화를 모아 현재 인원을 전송합니다. 이 값이 송출 중인 세션의 최대 동시 시청자 수(`studio_sessions.peak_viewer_connections`)보다 클 때만 저장합니다. 읽기 전용 서버에서는 기록을 건너뜁니다.
- `GET /api/live/broadcasts/history`는 `title`(부분 일치)·`start_date`·`end_date`(시작 시각 기준 KST 날짜, 양 끝 포함)·`limit`(기본 20, 최대 100)·`offset`을 받아 `{total, items}`를 최근 시작 순으로 반환합니다. 시작 전 방송과 상시 반복 라이브는 제외하고, 로그인은 필요 없습니다.
- `POST /api/live/broadcasts/{route_key}/watches`는 라이브 영상이 처음 재생될 때 `{browser_id}`(UUID)를 받아 시청 1건을 저장하고 `204`를 반환합니다. 진행 중인 방송만 저장하며, 같은 브라우저의 5분 안 재접속과 상시 반복 라이브는 저장하지 않습니다. 기록은 `browser_id`를 뺀 채 `enshora.live.watch.v1`로 발행됩니다. [작업 계획](docs/changes/037-live-watch/PLAN.md)
- `GET /api/live/broadcasts/options`는 Live 카탈로그의 카테고리 선택지(`{categories}`)를 반환합니다.
- `GET /api/live/broadcasts/search`는 방송·영상 제목 검색어 `q`와 선택 값 `after_id`, `limit`, `offset`을 받아 라이브·다시보기를 ID 오름차순으로 반환합니다. 기본값은 각각 0, 20, 0입니다. `{items, next_after_id, total_count}`의 전체 건수는 `after_id`와 `offset`에 관계없이 검색어에 맞는 건수입니다. 각 항목은 방송 목록 필드와 `broadcast_key`, `broadcast_title`, `playback_type`을 제공하며, 영상 제목이 비어 있으면 `video_title`에 방송 제목을 담습니다.
- `POST /api/live/broadcasts`는 `title`·`category_id`가 필수이며 생성한 방송 상세를 201로 반환합니다. 신규 방송의 `route_key`는 하이픈 없는 UUID v4(소문자 16진수 32자리)입니다. 기존 숫자 문자열도 유지하므로 화면 경로에는 응답의 `route_key`를 그대로 사용합니다. `thumbnail_url`은 선택 항목입니다. `is_recording_enabled`는 선택 항목이고 기본값은 `true`입니다. `false`면 녹화하지 않아 다시보기가 생기지 않으며, 만든 뒤에는 바꿀 수 없습니다. 이 값은 방송 상세 응답에 포함됩니다.
- `POST /api/live/broadcasts/{route_key}/products`는 Admin 토큰을 확인한 뒤 `{product_ids}`를 방송에 연결하고 `[{product_id, display_order}]`를 반환합니다. 처음 연결한 상품이 순서 `0`인 대표 상품이고, 이미 연결된 상품은 기존 순서를 유지합니다. 종료된 방송과 삭제된 상품은 `409`, Live에 아직 반영되지 않은 상품은 `503 PRODUCT_CATALOG_PENDING`을 반환합니다. 관리자 상품 화면은 상품을 저장한 뒤 이 API를 호출합니다([049](docs/changes/049-file-live-prerequisites/REVIEW.md)).
- `DELETE /api/live/broadcasts/{route_key}/products/{product_id}`는 방송에서 상품을 빼고, `PUT /api/live/broadcasts/{route_key}/products/{product_id}/representative`는 기존 대표와 자리를 맞바꿔 대표 상품으로 지정합니다. 둘 다 Admin 토큰을 확인하고 `204`를 반환합니다. 대표 상품을 빼면 다음 순서의 상품이 대표가 됩니다. 종료된 방송은 `409`, 연결되지 않은 상품은 `404`입니다([075](docs/changes/075-broadcast-product-manage/REVIEW.md)).
- `/api/live/broadcasts/{route_key}` 아래에서 상세 GET, `/likes` GET·POST, `/chat` GET·POST·WebSocket, `/notice` PUT·DELETE를 제공합니다. 채팅 GET은 최근 60개를 주고, `after_id`를 넣으면 그 뒤 채팅을 1,000개까지 줍니다. 녹화 업로더는 이것으로 채팅을 모아 재생 위치와 함께 `/media/replays/{route_key}.json`에 저장하고, 다시보기 화면이 이 파일을 읽습니다([034](docs/changes/034-replay-chat/REVIEW.md)). 좋아요 POST는 계정당 1개를 등록·취소하고, GET은 비로그인도 조회할 수 있습니다. 둘 다 `is_liked`와 계정 수인 `like_count`를 반환합니다. POST 본문의 `client_id`(1~64자)는 선택입니다. 좋아요와 채팅 작성은 User JWT를, 공지 전송·내리기는 Admin 토큰을 검증합니다. 공지는 방송당 하나이며 `broadcasts.notice_text`에 저장합니다.
- WebSocket 첫 메시지는 `{access_token}`(비회원은 null)입니다. `ready`의 `can_send`로 작성 가능 여부를, `notice`로 현재 공지를, `like_count`로 현재 좋아요 수를 알립니다. `{body}` 저장 후 같은 방송에 `message` 이벤트를, 공지 변경 후 `notice` 이벤트(`body`, 내리면 null)를 전송합니다. 관리자가 방송 상품을 추가하거나 빼거나 대표를 바꾸면 `products` 이벤트에 방송 상세와 같은 형식의 상품 목록(`products`)을 담아 보냅니다. 시청 화면은 상세를 다시 조회하지 않고 이 목록을 씁니다([078](docs/changes/078-product-event-payload/REVIEW.md)). 좋아요가 바뀌면 1초 동안의 변경을 묶어 `like` 이벤트(`like_count`, 등록한 화면의 `client_ids` 최대 36개)를 보내고, 접속 직후에도 한 번 보냅니다([079](docs/changes/079-live-like-broadcast/REVIEW.md)). 단일 워커 기준입니다.
- Live의 방송 생성과 스튜디오 세션 제어는 관리자 사이트(`admin.enshora.kro.kr`)의 Admin 토큰만 허용하며, Live가 `GET /api/admin/me`로 확인합니다. 세션 제어에는 `/api/live/studio/*`를 사용합니다. 송출 시작 API는 방송의 송출 세션을 만듭니다. 이미 송출을 시작한 방송이면 새로 만들지 않고 기존 세션을 이어서 사용합니다. 영상이 들어오면 세션 상태가 `publishing`으로 바뀌고, 송출을 종료한 방송은 다시 시작할 수 없어 409를 반환합니다. 영상은 `/media/{route_key}/whip`으로 보내고 `/whep`으로 봅니다. 같은 내부망에서만 되고, 시청에는 로그인이 필요 없습니다. 영상 서버는 송출자의 관리자 토큰을 확인하지 않습니다.

### 4.2. Live 데이터 계약
- [enshora_live 신규 스키마](backend/live/sql/001_schema.sql)는 방송 관련 원본 7개 테이블과 조회용 3개 테이블로 구성하며 채널 테이블과 컬럼 없이 초기화합니다. Live가 운영 쓰기를 담당합니다.
- Kafka Connect `.180`의 `enshora-live-mariadb-source`(서버 ID `184056`)가 방송·상품 연결·채팅·좋아요와 `studio_sessions` 종료 CDC를 발행합니다. `enshora.live.studio-session.v1`은 테스트 종료 방송으로 YARN 적재까지 확인했습니다. 기존 User 소스와 같은 토픽을 사용하므로 두 서비스에서 동일 업무를 동시에 쓰지 않습니다.
- [상품 소비자](backend/live/sync/product_catalog.py)가 `enshora.catalog.product.v2`에서 `product_catalog`를 갱신합니다. 삭제된 상품은 연결 기록을 유지하고 조회에서 제외합니다.
- 카테고리 전용 토픽이 없어 [이관 SQL](backend/live/sql/003_catalog.sql)로 `category_catalog`를 채웁니다. 카테고리 목록이 바뀌면 이 SQL을 다시 실행합니다.
- Live JWT 검증 후 기존 User `GET /api/me`로 계정 상태와 표시명을 확인합니다. `chat_authors`는 채팅 작성자의 ID와 표시명만 저장하며 CDC에서 제외합니다.
- User 상품 상세는 Live CDC로 갱신되는 로컬 방송·상품 연결 조회본을 읽습니다.

### 4.3. 관리자 Hadoop·Spark 상태와 머신러닝 통계

- 관리자 사이트는 `/pipeline`과 `/analytics`를 제공한다. 아래 API는 모두 기존 관리자 Bearer 인증을 사용한다.
- `GET /api/admin/pipeline/status`는 HDFS·YARN·Spark History별 응답 상태와 확인 시각을 반환한다. 서버 환경변수로 읽기 주소를 설정하며 Spark는 최근 최대 20개 애플리케이션의 실행 이력을 제공한다.
- `GET /api/admin/pipeline/overview`(관리자 인증)는 변경 수집 → 원본 저장 → 정리 → 계산 → 화면 반영 5단계 상태, 최근 집계 12회, 녹화 서버·MinIO 노드별 디스크 사용률(70% 이상 주의, 80% 이상 위험)을 반환한다. 조회에 실패한 항목만 `unavailable`로 표시한다. [작업 계획](docs/changes/037-admin-pipeline-overview/PLAN.md) Kafka 컨슈머 그룹별 밀림(`lags`)과 HDFS 블록 상태(`hdfs`)도 반환한다. [작업 계획](docs/changes/040-admin-pipeline-health/PLAN.md)
- `/api/admin/pipeline/monitors`와 `/api/admin/analytics/reports`는 목록·상세 조회, 생성(201), 부분 수정, 삭제(204)를 제공한다. 목록은 `after_id`·`limit`으로 페이지를 나눈다.
- `GET /api/admin/analytics/results`는 KST 날짜 범위(`start_date`·`end_date`, 양끝 포함), 선택적 `broadcast_key`와 페이지 조건으로 Admin DB의 일별 집계·감성 분석 결과를 읽는다. 항목별 수집 전 값은 `null`, 집계 완료 후 0건은 `0`으로 표시한다. 결제일 기준 총결제액(`gross_sales_amount`)과 결제 주문 수(`paid_order_count`), 환불일 기준 환불액(`refund_amount`)과 환불 주문 수(`refunded_order_count`), 결제 전 취소일 기준 취소 주문 수(`cancelled_order_count`)를 반환한다.
- 종료 방송의 좋아요는 Bronze CDC에서 종료 시각까지 계정별 최신 상태를 계산해 종료일(KST) 행의 `like_count`로 저장한다. `GET /api/admin/analytics/results`는 미집계 값을 `null`로 응답한다. 운영 적용은 별도다.
- 종료 방송의 누적 시청은 시청 시작일(KST)의 `watch_count`로 반환한다. 수집 범위를 확인할 수 없는 날짜는 `null`이며, 현재 접속 중인 시청자 수와 분리한다.
- 종료 방송의 상품 조회는 다시보기에서 발생한 조회를 포함해 조회일(KST)의 `product_view_count`로 반환한다. 수집 범위를 확인할 수 없는 날짜는 `null`로 반환한다.
- `GET /api/admin/security/overview`(관리자 인증)는 KST 날짜 범위(`start_date`·`end_date`, 최대 90일)의 보안 경보·연결 집계와 Snort·Fluent Bit·Kafka·Spark Gold 상태(`healthy`·`degraded`·`unknown`)를 반환한다. IP별 `alert_count`는 Gold에 없어 `null`이다. 최신 집계가 1시간을 넘기면 `is_stale`, 기간에 집계가 없으면 `has_data=false`다. 외부 유입 IP는 상위 100개만 반환한다. [DDL](backend/admin/sql/010_admin_security.sql) · 구현 완료, 운영 적용 전. [작업 계획](docs/changes/065-admin-security-tab/PLAN.md)
- [관리자 통계 DDL](backend/admin/sql/004_admin_analytics.sql)은 관리자 설정과 일별 통계 조회본 테이블을 추가한다. 종료 CDC → Bronze·Silver → YARN Gold → Admin DB 적재 및 API 조회가 `main`에 병합·배포되어 있으며, 관리자 로그인 후 실제 운영 화면 수치 대조가 남아 있다. [계획 및 검증](docs/changes/016-spark-gold-ml-ingestion/REVIEW.md)
- `pipeline/bronze/`에 Bronze 스트리밍, `pipeline/silver/`에 keyed Silver snapshot과 채팅 Silver(`chat_silver.py`), `pipeline/gold/gold_batch.py`에 종료 방송 Gold·KNU 기준선 배치가 구현되어 있다([066](docs/changes/066-gold-batch-split/PLAN.md)). Spark는 실제 User MSA 주문·주문품목 v2 topic을 구독하며, Admin 실시간 집계·목록도 상품·주문·주문품목 v2를 읽는다. Live `studio_sessions` CDC와 Gold 적재는 실제 클러스터에서 확인했다. KNU 파일 운영 배치·사람 검수 라벨 학습·최종 모델 평가는 별도 논의([#242](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/242)) 대상이며, 온라인 감성 모델 서빙은 포함하지 않는다. [016 구현 계획 및 검증](docs/changes/016-spark-gold-ml-ingestion/PLAN.md)

## 5. 프론트엔드 연동 현황 및 확인 원칙

- `015-user-demo-data-cutover`에서 사용자 화면의 과거 브라우저 목업(`demoBroadcasts.js` 등)을 제거하고 `user`·`live`·`video` 실 API로 전환했습니다. 장바구니 결제 UI(`CartDrawer.vue`)는 테스트 결제 API를 사용합니다.
- 관리자 방송 목록·상세·최근 채팅은 `/api/live/broadcasts` 조회 계약을 사용하고, 새 방송은 관리자 Bearer 토큰과 `{title, category_id, thumbnail_url(선택), is_recording_enabled(선택)}`를 `POST /api/live/broadcasts`에 보내도록 연결합니다. 실제 운영 환경에서의 최종 회귀 확인이 필요합니다.
- 프론트엔드와 백엔드를 연동하거나 화면 오류를 고칠 때는 **4개 서비스(`user`·`live`·`video`·`admin`)의 실제 엔드포인트**와 프론트엔드 호출 코드를 직접 대조해 불일치를 찾고([06-user-api-integration.md](docs/06-user-api-integration.md)), `docs/changes/`에 계약을 정리한 뒤 수정합니다.
- 운영 화면에서 API 실패를 데모 목업 데이터로 덮지 않고, 로딩·빈 상태·오류 상태를 구분합니다.

---

## 6. 데이터 모델과 소유권 (`main` 기준)

User의 원본과 조회본은 [003_user_schema.sql](backend/user/sql/003_user_schema.sql)에, 방송 원본은 [Live DDL](backend/live/sql/001_schema.sql)에 정의합니다. 새 User DB에는 `channels`, `channel_follows`, `products.channel_id`를 생성하지 않습니다. 기존 User DB의 컬럼·테이블 전환은 별도 배포로 진행합니다.

| 도메인 | 원본 테이블 | 소유 DB |
| --- | --- | --- |
| 회원 · 계정 | `users` | `enshora_user` |
| 관리자 · 대시보드 · 통계 | `admin_accounts`, `admin_realtime_*`, `admin_list_*`, `admin_pipeline_monitors`, `admin_analytics_*`, `admin_security_*` | `enshora_admin` |
| 카탈로그 · 검색어 | `categories`, `popular_keywords` | `enshora_user` |
| 상품 | `products`, `product_views` | `enshora_user` (MongoDB 상세·Elasticsearch 검색 전환 목표) |
| 방송 · 스튜디오 | `broadcasts`, `broadcast_tags`, `broadcast_products`, `broadcast_likes`, `broadcast_watches`, `studio_sessions` | `enshora_live` |
| 영상 자산 (쇼츠 · 다시보기) | `video_assets` | `enshora_video` |
| 채팅 | `chat_messages` | `enshora_live` |
| 커머스 | `carts`, `cart_items`, `orders`, `order_items` | `enshora_user` |

- **크롤러 API**: User 내부 API는 수집처와 상품번호를 키로 상품을 저장하고 식품 카테고리 코드를 `enshora_user.categories`에서 조회합니다. 크롤러는 `enshora-media/products/crawler/`에 이미지를 올린 뒤 `/media/products/crawler/파일명`을 저장합니다. 방송에 노출할 상품은 기존 관리자 연결 API에서 선택합니다. [카테고리 크롤러 계획](docs/changes/074-crawler-food-categories/PLAN.md)
- **크롤러 초기 적재**: 컬리·CJ더마켓·오아시스의 `--local --apply`는 지정한 `enshora_user`에 바인딩된 Raw SQL로 신규 상품과 초기 재고를 저장합니다. 초기 재고의 기본값은 `0`이며, 기존 상품 키는 건너뜁니다. 정가와 일반 할인율이 확인되면 기존 가격 컬럼에 기록하고, 가격 정보가 불완전하면 판매가와 할인율 `0`을 저장합니다. [로컬 초기 적재 계획](docs/changes/078-crawler-initial-load/PLAN.md) · [정가·할인율 계획](docs/changes/082-crawler-initial-prices/PLAN.md)
- **스키마 초기화 기준**: 서비스별 논리 DB 경계와 초기화 순서는 [docs/01-service-rdb-boundaries.md](docs/01-service-rdb-boundaries.md)와 [scripts/db/README.md](scripts/db/README.md)를 기준으로 합니다.

---

## 7. 인증과 권한 매트릭스

User 회원 원본에는 `role` 컬럼이 없습니다. 회원 응답과 User JWT는 `role: "user"`를 유지하며, Live는 기존 인증 계약을 사용합니다.

| 기능 | 현재 구현 상태 | 확정 필요 정책 |
| --- | --- | --- |
| 상품·방송·카탈로그 조회 | 비로그인 허용 | 유지 |
| 좋아요 등록·취소 · 채팅 작성 · 장바구니 · 주문 | `CurrentUser` 로그인 필수 | 유지 |
| 상품 등록·수정 (`POST /api/products`, `PUT /api/products/{product_id}`) | **관리자 Bearer 토큰 필수** | User가 Admin `GET /api/admin/me`로 활성 관리자 여부를 확인한 뒤 `enshora_user`에 저장 |
| 방송 생성·스튜디오 세션 제어 (`/api/live/broadcasts` POST · `/api/live/studio/*` 쓰기) | 관리자 사이트의 Admin 토큰 확인 | 방송·세션 소유권 정책 확정 필요 |
| 관리자 로그인·가입 (`/api/admin*`) | `POST /api/admin`, `POST /api/admin/signup`, `GET /api/admin/me` 구현 | `X-Admin-Signup-Key`로 가입을 제어하고, 독립 JWT와 `admin_accounts`의 활성 관리자 역할을 확인. 로그인 유지 시간 기본값은 480분이며, 송출 중 만료되면 화면을 유지하고 재로그인 창을 표시 ([068](docs/changes/068-admin-session-480/PLAN.md)) |

관리자 조회는 `GET /api/admin/dashboard`, `/api/admin/products`, `/api/admin/broadcasts`, `/api/admin/orders`를 제공합니다. 세 목록은 `after_id`와 `limit`으로 관리자 DB의 Kafka 조회본을 읽습니다. 초기 적재 확인 전에는 503을 반환합니다. 대시보드는 관리자 DB에 적재한 Kafka CDC 투영값을 읽습니다. 결제 주문 수(`paid_order_count`)는 `paid`·`refunded` 상태의 주문 수이고, 결제금액(`paid_order_amount`)은 `paid` 상태 주문의 `total_amount` 합계입니다. 채팅·좋아요는 엔티티별 최신 상태로 집계합니다. `admin_realtime_offsets`의 토픽·파티션별 checkpoint를 projection 갱신과 같은 트랜잭션에서 기록하고, 그 뒤 Kafka offset을 커밋합니다. Admin은 `enshora_admin`에만 접속합니다. 목록 이벤트 원본은 `enshora_user`와 `enshora_live`입니다. 운영 worker와 5초 이내 반영은 Jenkins 배포 및 실제 이벤트 검증 후 완료로 표시합니다.

`GET /api/admin/broadcasts/realtime`은 진행 중인 방송의 채팅 수·좋아요 수·결제 주문 수·결제 상품 수·결제금액을 최근 시작순으로 반환합니다. 같은 주문은 방송마다 한 번만 세고, 결제 상품 수(`sold_quantity`)와 결제금액(`sales_amount`)에는 `paid` 주문의 품목만 포함합니다. 방송 목록 또는 주문 v2 조회본 준비 전에는 503을 반환합니다. `route_key`를 지정하면 송출 중이거나 종료 후 24시간 이내인 그 방송만 `ended_at`과 함께 반환합니다. [전환 계획](docs/changes/006-msa-admin-service/PLAN.md), [Kafka 구현 계획](docs/changes/009-admin-kafka-realtime-dashboard/PLAN.md)

Admin 상품·방송 목록 응답과 새로 갱신하는 조회본에서 `channel_id`를 제거했습니다. 목록 워커는 해당 필드의 값 유무와 관계없이 CDC 이벤트를 처리합니다. 조회본 갱신과 `admin_list_offsets` 체크포인트를 같은 트랜잭션에 기록한 후 Kafka 오프셋을 커밋합니다.

Video의 쇼츠·다시보기 목록은 카테고리·검색어로 필터링합니다. `POST /api/video/replays/{route_key}/views`는 비로그인으로 호출할 수 있으며, 공개된 다시보기의 `view_count`를 1 증가시키고 `{"view_count": <int>}`를 반환합니다(미존재·비공개·숏클립 키는 `404 NOT_FOUND`). 프론트엔드는 다시보기 첫 `playing` 시 1회 호출해 화면 조회수를 갱신합니다([063](docs/changes/063-replay-view-count/PLAN.md)). Video 자산 응답에서 `channel_id`와 `channel_name`을 제거했습니다. 쇼츠 메타데이터 병합은 `channel_name` 없이 실행할 수 있습니다. 응답 키 이름 규칙으로 `route_key`는 영상 자신의 주소 키를, `broadcast_key`는 연결된 방송(`broadcasts`, 라이브·다시보기·클립 공통)의 `route_key`를 뜻합니다. 연결 방송이 없거나 삭제·미존재이면 `broadcast_key`는 `null`입니다([데이터 표준 용어](docs/data-standard/12-data-standard-terms.md#방송-키와-영상-키)).

Live 상품 워커와 Video 방송 워커는 CDC 이벤트의 `channel_id`를 사용하지 않습니다. 신규 Live 상품 조회본과 Video 방송 조회본은 채널 컬럼 없이 생성하며, 조회본 커밋 후 Kafka 오프셋을 커밋합니다.

---

## 8. 인프라 · 파이프라인 · 비기능 기준

- **운영 기반** — 온프레미스 VMware와 HAProxy Blue/Green 구성을 안정화합니다. Kubernetes는 후속 도입 계획입니다.
- **장애 감지** — [Prometheus](infra/monitoring/prometheus/README.md)와 [Grafana](infra/monitoring/grafana/README.md)를 사용하며 Discord 알림을 연동했습니다. 자동 복구 정책은 미정입니다.
- **보안 관제** — [패시브 IDS](docs/10-passive-ids-pipeline.md) 수집·집계 결과를 관리자 `/security`에서 `GET /api/admin/security/overview`로 조회합니다.
- **AI·ML** — 관리자 `/ml`은 집계 데이터의 학습 준비 상태와 감성 결과를 보여 줍니다. 팀의 학습용 데이터셋 구축과 저장소의 [후속 가공 작업](pipeline/ai_ready/README.md)을 구분합니다.

- **인프라 IP 맵 및 구축 순서**: [infra/README.md](infra/README.md) 기준 (`192.168.0.0/24`)
- **무중단 배포 원칙**: [docs/02-live-zero-downtime-deploy.md](docs/02-live-zero-downtime-deploy.md) · [infra/jenkins/README.md](infra/jenkins/README.md)
- **데이터 파이프라인**: [pipeline/README.md](pipeline/README.md)
  - Kafka Connect (`kafka-01:8083`): Debezium MariaDB `3.8.0.Final` → `enshora.catalog.product.v2`(User MSA, 기존 검색 호환용 `v1` 병행) → MongoDB Sink `3.2.0`(`$set` 부분 업데이트·삭제) + Confluent ES Sink `16.0.1`(HTTPS ES 9.6 색인·삭제) 구성 ([docs/kafka/user.md](docs/kafka/user.md))
  - 관리자 실시간 projection worker 코드와 systemd/Jenkins 설정은 [docs/kafka/admin.md](docs/kafka/admin.md)에 정리했습니다. 핵심 지표의 갱신 지연 목표는 5초 이내입니다.
  - Hadoop · Spark: [pipeline/](pipeline/README.md)의 단계별 폴더에 Bronze·Silver·Gold 잡을 구현했다. 실행 방법은 [Spark 잡 안내](pipeline/script/README.md)에 있다. YARN 실행과 Admin DB(`admin_analytics_results`) 적재, Admin 통계 API가 `main`에 병합·배포되어 있으며 관리자 화면 수치 대조가 남아 있다.
- **성능 벤치마크 기준(참고치)**: [docs/05-load-tests.md](docs/05-load-tests.md)
  - 라이브 송출: P2P 8명(송출 CPU 99.6%, 11 FPS) → MediaMTX 20명(CPU 23.1%, 30 FPS)
  - 상품 검색(20만 건, 동시 50): MariaDB 158.3 RPS (P95 650ms) → Elasticsearch 792.4 RPS (P95 97ms)
- **디자인 시스템 기준**: [docs/04-design-system.md](docs/04-design-system.md) · [frontend/DESIGN.md](frontend/DESIGN.md)
