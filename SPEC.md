# SPEC.md — Enshora 시스템 명세 (`main` 기준선)

> **역할**: 현재 `main`의 실제 구현과 목표 아키텍처, 서비스·데이터·인증 계약을 구분해 정리하는 기술 기준서입니다.
> 관리: 총괄 · 백엔드 / 상태 표기: `구현`(코드 존재) · `연동`(실제 연결 확인) · `목업` · `스타터` · `계획`

---

## 1. 기준선

- **배포 상태**: `main` 기준 이용자·관리자 웹과 4개 백엔드가 운영 환경에 배포되어 개발·검증 중입니다(상세 검증: [docs/changes/](docs/changes/)).
- **서비스별 전용 DB**: `enshora_user`([003_user_schema.sql](backend/user/sql/003_user_schema.sql), 원본 9 + 조회본 2), `enshora_live`([001_schema.sql](backend/live/sql/001_schema.sql)), `enshora_video`([001_schema.sql](backend/video/sql/001_schema.sql)), `enshora_admin`([backend/admin/sql/](backend/admin/sql/)). `backend/user/sql/001_schema.sql`은 과거 공용 DB 호환 테스트용입니다.
- **레거시(`v1`) 종료**: 과거 6테이블 구조(`live_products` 등)와 이관 스크립트([002_migrate_legacy_enshora.sql](scripts/db/002_migrate_legacy_enshora.sql))는 기준에서 제외합니다.

---

## 2. 현재 구현 vs 목표 아키텍처

| 영역 | 현재 `main` 실제 상태 | 상태 | 목표 아키텍처 |
| --- | --- | :---: | --- |
| 이용자 API (`user:8000`) | 회원·카탈로그·상품·장바구니·주문 API, 방송 조회본 ([application.py](backend/user/application.py)) | `구현`·배포 | `enshora_user` 및 소비자 연동 안정화 |
| 관리자 API (`admin:8100`) | 독립 인증·목록 조회본, Kafka 실시간 투영, 파이프라인·통계·보안 API ([main.py](backend/admin/main.py), [realtime/](backend/admin/realtime/)) | `구현`·배포 | `enshora_admin`·Kafka 워커 운영 연동 |
| 영상 API (`video:8200`) | `enshora_video` + 7개 API(`/clips`, `/replays`, `/views`, `/assets`) + 방송 조회본 워커 ([application.py](backend/video/application.py)) | `구현`·배포 | `/api/video/*` 라우팅·워커 상시 운영 |
| 라이브 API (`live:8000`) | 방송·시청 기록·좋아요·채팅·스튜디오·녹화 업로더(MinIO→Video), 전용 DB·CDC 검증 ([application.py](backend/live/application.py)) | `구현`·배포 | 송출·시청 안정화 |
| 프론트엔드 (`frontend/`) | Vue 3 SPA(이용자·관리자 호스트 분리, 과거 목업 제거·실 API 연동) | `구현`·배포 | 운영 전 화면 회귀 검증 |
| MariaDB 10.11 | 4개 서비스 전용 논리 스키마 운영 | `구현`·배포 | DB별 최소 권한 계정·CDC 소스 정착 |
| 상품 검색 · 상세 | [User 저장소](backend/user/product/repository.py) MariaDB 운영 조회 + Kafka CDC로 ES/Mongo 동기화 | `구현` | 상품 검색만 ES 전환 설정 제공, 상품 상세 MongoDB 전환은 후속 단계 |
| 실시간 영상 · 녹화 | MediaMTX WHIP/WHEP([011](docs/changes/011-live-webrtc-lan/REVIEW.md)), 자동 녹화·다시보기([022](docs/changes/022-live-recording-replay/REVIEW.md)), 방송별 녹화 끄기([060](docs/changes/060-broadcast-recording-option/REVIEW.md)) | `연동`·배포 (내부망) | 녹화·다시보기 안정화 |
| 실시간 채팅 | Live REST·WebSocket 및 관리자 공지 전송·내리기 ([021](docs/changes/021-admin-chat-notice/REVIEW.md)) | `구현`·배포 | 운영 모니터링 강화 |
| 데이터 파이프라인 | Debezium CDC + MongoDB/ES 9.6 Sink([10-kafka-sink-plugins.sh](infra/vm-bootstrap/10-kafka-sink-plugins.sh)), Spark Bronze/Silver/Gold([pipeline/](pipeline/README.md#단계별-폴더)) 예약 실행([script/](pipeline/script/README.md)) | `구현`·적재 확인 | 관리자 화면 수치 대조 완료 |
| 크롤러 | 식품 상품 User API 적재·이미지 MinIO 업로드·미완료 배치 로컬 기록 ([crawlers/](scripts/crawlers/README.md)) | `구현` | 내부 라우팅·CDC 운영 검증 |
| CI/CD 배포 | HAProxy + Blue/Green + 5개 Jenkins 파이프라인(`backend`·`frontend`·`admin`·`video`·`live`) | `구현` | 온프레미스 배포 안정화 |

---

## 3. 서비스 경계와 라우팅

| 서비스 | 포트 | 배포 서버 | 현재 상태 | 담당 범위 |
| --- | :---: | --- | --- | --- |
| `backend/user/` | `8000` | `fastapi-01`/`02` (Blue/Green) | 배포 완료 | 회원 인증, 카탈로그, 상품 조회·검색, 장바구니·주문 |
| `backend/admin/` | `8100` | `fastapi-01`/`02` (독립 `.venv`) | 배포 완료 | 관리자 인증·권한, 상품·방송 운영, 실시간 대시보드·통계·보안 |
| `backend/video/` | `8200` | `fastapi-01`/`02` (독립 `.venv`) | 배포·CDC E2E 완료 | 숏클립·다시보기 메타데이터 및 재생 목록 |
| `backend/live/` | `8000` | `mediamtx-01` (`.173`) | 배포·쓰기 전환([010](docs/changes/010-live-write-cutover/REVIEW.md))·MediaMTX 연동([011](docs/changes/011-live-webrtc-lan/REVIEW.md)) | 방송 상태·스튜디오·MediaMTX 연동, 채팅·좋아요 |

- **HAProxy 라우팅**([haproxy.cfg](infra/haproxy/haproxy.cfg)): `/api/admin*` → `admin`, `/api/video*` → `video`, `/api/live*` 및 기존 방송·스튜디오 조회 → `live`, 나머지 공개 `/api/*` → `user`로 전달합니다.
- **차단 · 내부 경로**: 기존 좋아요·채팅·스튜디오 쓰기 경로는 `410`을 반환하며, 내부 크롤러 포트 `8443`은 User·Live 내부 경로만 허용합니다. 관리자 운영 활성화 시 `admin.map`과 슬롯 준비가 필요합니다([배포 절차](infra/jenkins/README.md)).

---

## 4. 서비스별 핵심 계약

전체 엔드포인트 목록은 [06-user-api-integration.md](docs/06-user-api-integration.md), 상세 스키마는 각 서비스 `schemas.py`와 OpenAPI(`/docs`)를 단일 출처로 삼습니다.

### 4.1 User (`backend/user/`, `:8000`)

- **배송비 · 테스트 결제**: 유료 배송 상품 포함 소계 30,000원 미만 시 배송비 3,000원입니다([repository.py](backend/user/commerce/repository.py)). `TEST_PAYMENT_ENABLED=true`일 때 `{request_id, total_amount}`로 금액·재고 검증, 재고 차감, `paid` 주문 저장, 장바구니 비우기를 한 트랜잭션으로 처리하며 동일 요청 재시도는 멱등하게 기존 주문을 반환합니다.
- **취소 · 환불 · 재고 복구**: 본인의 `pending` 주문은 취소, `paid` 테스트 주문은 전액 환불할 수 있습니다(시각은 UTC, 환불 후에도 `paid_at` 보존, UI에서는 `paid`를 `배송 준비 중` 표시). 결제 대기 주문은 재고를 유지하며 차감 재고는 첫 전액 환불 시에만 복구합니다(배포 전 [008_order_stock_deduction.sql](backend/user/sql/008_order_stock_deduction.sql) 적용, 기존 주문 기본값 `0`, [연동 가이드](docs/07-user-api-frontend-handoff.md)).
- **상품 조회 · 검색 이벤트**: 비회원도 `POST /api/product-views`(`{view_id, product_id, broadcast_id}`)로 방송 경유 상품 조회를 기록하며(상세 GET 미기록, 배포 전 [007_user_dashboard_metrics.sql](backend/user/sql/007_user_dashboard_metrics.sql) 적용·백필 없음, [044](docs/changes/044-user-product-view-cdc/REVIEW.md)), `POST /api/search-events`(`{event_id, keyword}` 1~80자)는 Kafka 발행 시 `204`·오류 `422`·발행 실패 `503 SEARCH_EVENT_UNAVAILABLE`을 반환합니다(수집 비활성 시 유효 요청 `204`).
- **인기 검색어 배치**: 매시 0분·30분 방송 Gold 성공 후 검색 이벤트를 HDFS Bronze에 적재하고, 직전 24시간 이벤트 ID 중복 제거 상위 8개를 `enshora_user.popular_keywords`에 반영합니다([089](docs/changes/089-popular-keyword-batch/PLAN.md)).
- **검색 · 카테고리 · 채널 제거**: `GET /api/products/search`는 `q`·`category`·`after_id`(0)·`limit`(20)·`offset`(0)으로 `{items, next_after_id, total_count}`를 반환합니다. 상품 등록·수정은 선택 `category_id`(수정 생략 시 유지, `null` 시 해제, 미존재 `422 INVALID_CATEGORY`, 배포 전 [006_add_product_category.sql](backend/user/sql/006_add_product_category.sql) 적용)를 지원하며 상품·장바구니에서 `channel_id`·`channel_name`을 제거했습니다.
- **상품 검색 엔진**: `PRODUCT_SEARCH_BACKEND`의 기본값은 `mariadb`입니다. `elasticsearch`를 켜면 완성형 한글 검색어를 기존 v2 색인의 `name.keyword`로 부분 검색하고, 가격·재고·방송 연결은 MariaDB에서 조회합니다. 그 밖의 검색어, ES 조회 범위 초과, 색인과 원본 불일치, ES 장애는 기존 SQL로 처리합니다. API와 화면 계약은 같습니다.

### 4.2 Live (`backend/live/`, `.173:8000`)

- **헬스 · 읽기 전용**: `/health`, `/api/health`, `/api/live/health`를 제공하며, 쓰기 인계 전 기본값 `DB_READ_ONLY=true`에서는 쓰기 요청에 `503`을 반환합니다([005](docs/changes/005-msa-live-service/PLAN.md)).
- **목록 · 이력 · 검색**: `GET /api/live/broadcasts`는 `is_live=true`일 때 진행 중(`started_at` 존재·`ended_at` 없음) 방송만 반환하며 상시 반복 영상을 제외합니다. `GET /api/live/broadcasts/history`는 KST 시작일 범위로 과거 방송을 조회합니다.
- **라이브·다시보기 검색**: `GET /api/live/broadcasts/search`는 방송 제목, 영상 제목 또는 연결된 미삭제 상품명에 검색어가 포함된 방송을 ID 오름차순으로 반환합니다. 중복 방송, 녹화가 꺼진 종료 방송, 상시 반복 영상은 제외합니다. `total_count`에는 `after_id`와 `offset`을 적용하기 전의 일치 방송 수를 담습니다.
- **시청자 수 · 시청 기록**: 동시 시청자 수(`viewer_count`, 관리자 제외)는 1초 단위로 모아 전송하고 최대값만 `studio_sessions.peak_viewer_connections`에 기록합니다. `POST .../watches`는 `{browser_id}` 기준 5분 내 재접속·상시 반복을 제외해 기록하고 `browser_id` 없이 `enshora.live.watch.v1`로 발행합니다([037](docs/changes/037-live-watch/PLAN.md)).
- **방송 생성 · 녹화**: `POST /api/live/broadcasts`(Admin 토큰)는 `title`·`category_id` 필수, `thumbnail_url`·`is_recording_enabled`(기본 `true`, 생성 후 변경 불가) 선택으로 생성합니다([060](docs/changes/060-broadcast-recording-option/REVIEW.md)). 신규 `route_key`는 하이픈 없는 32자 소문자 UUID v4이며 기존 숫자 키도 공존하므로 응답의 `route_key`를 그대로 사용합니다.
- **방송 상품 관리**: Admin 토큰으로 연결(`POST .../products`, 첫 상품이 순서 `0` 대표)·해제(`DELETE`)·대표 지정(`PUT .../representative`)을 수행합니다. 종료 방송·삭제 상품은 `409`, 미연결 상품은 `404`, Live 미반영 상품은 `503 PRODUCT_CATALOG_PENDING`입니다([049](docs/changes/049-file-live-prerequisites/REVIEW.md)·[075](docs/changes/075-broadcast-product-manage/REVIEW.md)).
- **채팅 · 좋아요 · 공지**: 채팅 GET은 최근 60개(`after_id` 지정 시 최대 1,000개)를 반환하며 녹화 업로더가 `/media/replays/{route_key}.json`으로 저장해 다시보기에서 재생합니다([034](docs/changes/034-replay-chat/REVIEW.md)). 좋아요(계정당 1개 토글, `client_id` 선택)·채팅 작성은 User JWT, 공지(`broadcasts.notice_text` 방송당 1개)는 Admin 토큰을 검증합니다.
- **WebSocket 계약**: 첫 메시지로 `{access_token}`을 보내며 비회원은 `null`로 연결할 수 있습니다. `ready`의 `can_send`로 작성 가능 여부를 알리고 `message`·`notice`·`viewers`·`products`(상품 목록 페이로드 포함, [078](docs/changes/078-product-event-payload/REVIEW.md))·`like`(1초 배치, `client_ids` 최대 36개, [079](docs/changes/079-live-like-broadcast/REVIEW.md))·`ended`(송출 종료 시 1회, 시청 화면은 1초 뒤 방송 종료 표시, [091](docs/changes/091-live-ended-event/REVIEW.md)) 이벤트를 브로드캐스트합니다(단일 워커 기준).
- **스튜디오 · MediaMTX**: `/api/live/studio/*`는 Admin 토큰(`GET /api/admin/me`)을 확인합니다. 진행 중 방송은 기존 세션을 재사용하고 종료된 방송은 재시작할 수 없습니다(`409`). 영상은 내부망 전용으로 `/media/{route_key}/whip` 송출(영상 서버 토큰 미검증), `/whep` 비로그인 시청을 사용합니다.

### 4.3 Video (`backend/video/`, `:8200`)

- **목록 · 조회수**: 숏클립·다시보기 목록은 카테고리·검색어 필터를 지원합니다. `POST /api/video/replays/{route_key}/views`는 비로그인 첫 재생 시 공개 다시보기 `view_count`를 1 증가시키고 `{"view_count": <int>}`를 반환합니다(미존재·비공개·쇼츠 `404`, [063](docs/changes/063-replay-view-count/PLAN.md)).
- **키 명명 · 채널 제거**: `route_key`는 영상 키, `broadcast_key`는 연결 방송 키(미연결·삭제 시 `null`)입니다([표준 용어](docs/data-standard/01-데이터-표준-용어.md#방송-키와-영상-키)). 자산 응답에서 `channel_id`·`channel_name`을 제거했으며 쇼츠 병합도 `channel_name` 없이 실행합니다.
- **조회본 워커**: Video 방송 워커와 Live 상품 워커는 `channel_id` 없이 로컬 조회본을 커밋한 뒤 Kafka 오프셋을 커밋합니다.

### 4.4 Admin (`backend/admin/`, `:8100`)

가입(`/signup`)·로그인(`POST /api/admin`)을 제외한 운영 API는 관리자 Bearer 토큰을 사용하며 `enshora_admin`만 조회합니다.

- **실시간 대시보드 · 목록**: `/dashboard`, `/products`, `/broadcasts`, `/orders`, `/broadcasts/realtime`은 Kafka CDC 조회본을 읽습니다(초기 적재 전 `503`, 응답·조회본 `channel_id` 제거).
- **집계 기준 · 체크포인트**: `paid_order_count`는 `paid`·`refunded` 주문 수, 결제금액(`paid_order_amount`·`sales_amount`)과 `sold_quantity`는 `paid` 주문 기준이며, `/broadcasts/realtime`은 `route_key` 지정 시 종료 후 24시간 이내 방송도 `ended_at`과 함께 반환합니다. 조회본 갱신과 체크포인트(`admin_realtime_offsets`·`admin_list_offsets`)를 같은 트랜잭션에 기록한 뒤 Kafka 오프셋을 커밋합니다([006](docs/changes/006-msa-admin-service/PLAN.md)·[009](docs/changes/009-admin-kafka-realtime-dashboard/PLAN.md)).
- **파이프라인 상태 · 개요**: `/pipeline/status`(HDFS·YARN·Spark History 최근 20개 앱), `/pipeline/overview`(5단계 상태, 최근 집계 12회, 녹화 서버·MinIO 디스크 70% 주의/80% 위험, Kafka `lags`, HDFS 블록, 실패 항목만 `unavailable`, [037](docs/changes/037-admin-pipeline-overview/PLAN.md)·[040](docs/changes/040-admin-pipeline-health/PLAN.md)), `/pipeline/monitors` CRUD를 제공합니다.
- **종료 방송 통계**: `/analytics/results`(KST 날짜 범위·`broadcast_key`)와 `/analytics/reports` CRUD를 제공합니다. 결제·환불·취소·좋아요·누적 시청·상품 조회를 반환하며 미수집은 `null`, 집계 0건은 `0`입니다(종료 방송 좋아요 운영 적용 별도, [004_admin_analytics.sql](backend/admin/sql/004_admin_analytics.sql)).
- **Spark · 감성 배치 현황**: Bronze·Silver(`chat_silver.py`)·Gold(`gold_batch.py`)·KNU 기준선이 구현·배포되어 있으며 관리자 화면 수치 대조가 남아 있습니다(KNU 운영 배치·라벨 학습·최종 평가는 [#242](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/242) 논의 대상, 온라인 서빙 제외, [016](docs/changes/016-spark-gold-ml-ingestion/REVIEW.md)·[066](docs/changes/066-gold-batch-split/PLAN.md)).
- **보안 관제**: `/security/overview`(KST 최대 90일)는 보안 경보·연결 집계와 Snort·Fluent Bit·Kafka·Spark Gold 상태(`healthy`/`degraded`/`unknown`), 외부 유입 IP 상위 100개(`alert_count=null`), 1시간 경과 시 `is_stale`, 데이터 없으면 `has_data=false`를 반환합니다([010_admin_security.sql](backend/admin/sql/010_admin_security.sql) · 운영 배포·타이머 적용 완료, [065](docs/changes/065-admin-security-tab/REVIEW.md)).

---

## 5. 데이터 소유권과 동기화

| 도메인 | 원본 테이블 | 소유 DB |
| --- | --- | --- |
| 회원 · 계정 | `users` | `enshora_user` |
| 카탈로그 · 검색어 | `categories`, `popular_keywords` | `enshora_user` |
| 상품 | `products`, `product_views` | `enshora_user` (상세 MongoDB·검색 ES 전환 목표) |
| 커머스 | `carts`, `cart_items`, `orders`, `order_items` | `enshora_user` |
| 방송 · 스튜디오 · 채팅 | `broadcasts`, `broadcast_tags`, `broadcast_products`, `broadcast_likes`, `broadcast_watches`, `studio_sessions`, `chat_messages` | `enshora_live` |
| 영상 자산 | `video_assets` | `enshora_video` |
| 관리자 · 대시보드 · 통계 · 보안 | `admin_accounts`, `admin_realtime_*`, `admin_list_*`, `admin_pipeline_monitors`, `admin_analytics_*`, `admin_security_*` | `enshora_admin` |

- **Live · User 조회본 동기화**: Kafka Connect(`.180`)의 `enshora-live-mariadb-source`(서버 ID `184056`)가 방송·상품 연결·채팅·좋아요·시청 기록(`broadcast_watches`)·`studio_sessions` CDC를 발행합니다(기존 User 소스와 토픽 공유 시 동시 쓰기 금지). Live는 `enshora.catalog.product.v2`로 `product_catalog`를 갱신하며([product_catalog.py](backend/live/sync/product_catalog.py), 삭제 상품 조회 제외), 카테고리는 [003_catalog.sql](backend/live/sql/003_catalog.sql)로 이관하고 `chat_authors`는 CDC에서 제외합니다. User 상품 상세는 Live CDC 기반 로컬 방송 조회본을 읽습니다.
- **크롤러 적재**: 내부 API는 수집처·상품번호 키와 `categories` 코드로 상품을 저장하고 이미지는 MinIO(`/media/products/crawler/`)에 올립니다([074](docs/changes/074-crawler-food-categories/PLAN.md)). `--local --apply` 초기 적재는 바인딩 Raw SQL로 신규 상품만 저장하며 재고 기본값은 `0`, 확인된 정가·할인율만 기록합니다([078](docs/changes/078-crawler-initial-load/PLAN.md)·[082](docs/changes/082-crawler-initial-prices/PLAN.md)).
- **상세 기준**: DB 경계·초기화는 [01-service-rdb-boundaries.md](docs/01-service-rdb-boundaries.md)·[scripts/db/README.md](scripts/db/README.md), Kafka 토픽·컨슈머 그룹 계약은 [docs/kafka/README.md](docs/kafka/README.md)를 따릅니다.

---

## 6. 인증 · 권한 매트릭스와 프론트 연동 원칙

`enshora_user.users`에는 `role` 컬럼이 없으며 User 응답·JWT는 `role: "user"`를 유지합니다.

| 기능 | 현재 인증 방식 | 정책 · 비고 |
| --- | --- | --- |
| 상품 · 방송 · 카탈로그 조회 | 비로그인 허용 | 유지 |
| User 로그인 (`POST /api/login`) | `login_id` · 비밀번호 | User JWT 발급(기본 만료 120분, `AUTH_TOKEN_EXPIRE_MINUTES`로 조정, 자동 갱신 없음) |
| 좋아요 토글 · 채팅 작성 · 장바구니 · 주문 | `CurrentUser` (User JWT) | Live는 검증 후 User `GET /api/me`로 계정 상태·표시명 확인 |
| 상품 등록 · 수정 (`POST`/`PUT /api/products`) | **Admin Bearer 필수** | User가 Admin `GET /api/admin/me` 검증 후 `enshora_user`에 저장 |
| 방송 생성 · 스튜디오 제어 (`/api/live/broadcasts` POST · `/studio/*`) | **Admin Bearer 필수** | 송출자별 소유권 정책은 추가 합의 필요 |
| 관리자 가입 (`POST /api/admin/signup`) | `X-Admin-Signup-Key` 헤더 | 가입키 검증 후 `admin_accounts`에 등록 |
| 관리자 로그인 (`POST /api/admin`) | `login_id` · 비밀번호 | 독립 Admin JWT 발급(기본 만료 480분, 송출 중 만료 시 화면 유지·재로그인 창 표시, [068](docs/changes/068-admin-session-480/PLAN.md)) |
| 관리자 확인 · 운영 API (`GET /api/admin/me` 등) | **Admin Bearer 필수** | `admin_accounts` 활성 관리자 검증 |

- **프론트 연동 원칙**: `015-user-demo-data-cutover`에서 브라우저 목업을 제거하고 4개 서비스 실 API로 전환했습니다. 운영 화면에서 API 실패를 목업으로 덮지 않고 로딩·빈 상태·오류 상태를 구분하며, 연동 변경 시 [06-user-api-integration.md](docs/06-user-api-integration.md)와 실제 라우터를 대조합니다.

---

## 7. 인프라 · 파이프라인 · 비기능 기준

| 영역 | 기준 및 상세 문서 |
| --- | --- |
| **인프라 · IP 대역** | 온프레미스 VMware(`192.168.0.0/24`) · HAProxy Blue/Green 운영 안정화(Kubernetes는 후속 계획) · [infra/README.md](infra/README.md) |
| **무중단 배포** | 5개 서비스별 Jenkins 파이프라인 · [docs/02-live-zero-downtime-deploy.md](docs/02-live-zero-downtime-deploy.md) · [infra/jenkins/README.md](infra/jenkins/README.md) |
| **모니터링 · 보안** | [Prometheus](infra/monitoring/prometheus/README.md)·[Grafana](infra/monitoring/grafana/README.md) + Discord 알림(자동 복구 미정), [패시브 IDS](docs/10-passive-ids-pipeline.md) → `/security` |
| **CDC · 파이프라인** | Debezium `3.8.0.Final` → MongoDB Sink `3.2.0` · Confluent ES Sink `16.0.1`([user.md](docs/kafka/user.md)), Admin 실시간 워커 5초 목표([admin.md](docs/kafka/admin.md)), Spark Bronze/Silver/Gold([pipeline/README.md](pipeline/README.md)·[script/](pipeline/script/README.md)), AI·ML 후속 가공([ai_ready/](pipeline/ai_ready/README.md)) |
| **성능 참고치** | 라이브 송출 P2P 8명(CPU 99.6%, 11 FPS) → MediaMTX 20명(23.1%, 30 FPS) / 상품 검색 20만 건·동시 50 MariaDB 158.3 RPS(P95 650ms) → ES 792.4 RPS(P95 97ms) ([05-load-tests.md](docs/05-load-tests.md)) |
| **디자인 시스템** | [docs/04-design-system.md](docs/04-design-system.md) · [frontend/DESIGN.md](frontend/DESIGN.md) |
