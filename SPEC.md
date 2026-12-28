# SPEC.md — Enshora 시스템 명세 (`v2` 기준선)

> **이 문서의 역할**: [INTENT.md](INTENT.md)의 목표를 **현재 실제 코드(`v2`)**와 **앞으로 옮겨갈 목표 아키텍처**로 나누어 명확히 정의하는 기술 기준서입니다.
>
> - **관리 주체**: 총괄(테크리드) · 백엔드 담당자
> - **갱신 시점**: API 계약·DB 스키마·서비스 경계가 바뀔 때 해당 담당자가 함께 갱신
> - **핵심 원칙**: 코드에 **실제로 구현된 것**과 **아직 계획·스타터 상태인 것**을 절대 섞어 쓰지 않습니다.
> - **상태 표기**: `구현`(코드 존재) · `연동`(프론트↔백엔드 실제 연결 확인) · `목업`(브라우저 임시 데이터) · `스타터`(헬스체크만 존재) · `계획`(미구현)

---

## 1. 기준 버전과 출발점

- **기준 브랜치**: `v2` (운영 머지·자동 배포 기준 브랜치는 `main`)
- **DB 기준선**: [backend/user/sql/001_schema.sql](backend/user/sql/001_schema.sql) (단일 `enshora` DB, **16개 테이블 · 22개 FK**)
- **레거시(`v1`) 종료 선언**: 과거 `v1`의 6테이블 구조(`live_products`, `live_broadcasts`, `live_videos`, `short_videos`)와 `v1` 기반 이관 스크립트([scripts/db/002_migrate_legacy_enshora.sql](scripts/db/002_migrate_legacy_enshora.sql))는 **더 이상 기준이 아닙니다**. 향후 4개 논리 DB 분리는 **현재 `v2` 16개 테이블에서 직접 설계·분리**합니다.

---

## 2. 현재 구현 vs 목표 아키텍처 대조표

| 영역 | 현재 `v2` 실제 상태 | 상태 | 목표 아키텍처 |
| --- | --- | :---: | --- |
| 이용자 핵심 API (`user:8000`) | 7개 도메인 29개 API 구현 ([application.py](backend/user/application.py)) | `구현` | `user` 핵심 도메인 유지, `admin`/`video`/`live` 책임 점진 이관 |
| 관리자 API (`admin:8100`) | 독립 관리자 인증·목록 조회, Kafka CDC 대시보드 투영 코드 ([admin/main.py](backend/admin/main.py), [admin/realtime/](backend/admin/realtime/)) | `구현` · 운영 소비 검증 대기 | `enshora_admin` DB와 Kafka worker 운영 연동 |
| 영상 API (`video:8200`) | `enshora_video` 독립 DB + 6개 API(`/api/video/clips`, `/replays`, `/assets`) + Kafka 조회본 동기화 ([video/application.py](backend/video/application.py)) | `구현` | HAProxy `/api/video/*` 라우팅 전환 및 MinIO 업로드 연동 |
| 라이브 API (`live:8000`) | `/health`, `/api/health`만 존재 ([live/main.py](backend/live/main.py)) | `스타터` | 단독 서버(`.164`) 송출·시그널링·실시간 상태·채팅 |
| 프론트엔드 (`frontend/`) | Vue 3 SPA 구현, 일부 API는 `v1` 경로·목업 혼재 | `목업`+`구현` | 모든 핵심 화면을 `v2` 실제 API와 연동 |
| RDB (MariaDB 10.11) | 단일 `enshora` DB 16테이블 ([001_schema.sql](backend/user/sql/001_schema.sql)) | `구현` | 동일 MariaDB 내 4개 논리 DB(`enshora_user`/`admin`/`video`/`live`)로 `v2` 기준 분리 |
| 검색 | MariaDB `LIKE` 검색 ([product/repository.py](backend/user/product/repository.py)) | `구현` | Elasticsearch 9.6 색인·검색 전환 |
| 실시간 영상 | 브라우저 WebRTC 코드 + MediaMTX 설정·벤치마크 | `계획` | MediaMTX(WHIP/WHEP) + `live` 서비스 연동 |
| 실시간 채팅 | `user` 서비스 REST 조회/작성 (`chat_messages` 저장) | `구현` | WebSocket 실시간 전송 정책 확정 후 연동 |
| 데이터 파이프라인 | Debezium MariaDB CDC + Kafka Connect MongoDB/ES 9.6 Sink 연동 완료 ([10-kafka-sink-plugins.sh](infra/vm-bootstrap/roles/10-kafka-sink-plugins.sh)), Logstash 테스트 설정 | `구현`/`계획` | 방송·주문·실시간 지표 커넥터/컨슈머 확장 + Hadoop/Spark 잡 |
| 크롤러 | `v2` 스키마(`products`, `broadcast_products`) 독립 실행 ([scripts/crawlers/](scripts/crawlers/README.md)) | `구현` | 별도 VM에서 단독 스케줄 실행 |
| 배포 (CI/CD) | HAProxy + Nginx/FastAPI Blue/Green + Jenkins (배포 전 테스트는 개발 머신 실행) | `구현` | 4개 서비스 라우팅 확장 및 PR 자동 CI 연동 |

---

## 3. 서비스 경계와 배포 위치

| 서비스 폴더 | 기본 포트 | 배포 서버 | 현재 상태 | 향후 담당 범위 |
| --- | :---: | --- | --- | --- |
| `backend/user/` | `8000` | `fastapi-01` / `fastapi-02` (Blue/Green) | 29개 API 운영 구현 | 회원 인증, 카탈로그, 상품 조회·검색, 장바구니·주문 |
| `backend/admin/` | `8100` | `fastapi-01` / `fastapi-02` (독립 `.venv`) | E1 API·배포 설정 구현, 운영 반영 대기 | 관리자 인증·권한, 상품·방송 관리, 대시보드 집계 |
| `backend/video/` | `8200` | `fastapi-01` / `fastapi-02` (독립 `.venv`) | `enshora_video` 독립 DB + 6개 API · Kafka CDC E2E 완료 | 숏클립·다시보기 메타데이터 및 재생 목록 |
| `backend/live/` | `8000` | `haproxy-01` (단독 서버 `.164`) | 스타터 | 라이브 방송 생성·상태, MediaMTX/시그널링, 실시간 채팅 |

- [HAProxy 설정](infra/haproxy/haproxy.cfg)은 `/api/admin`과 그 하위 경로를 관리자 슬롯으로, `/api/video`와 그 하위 경로를 영상 슬롯으로 보냅니다. 나머지 API는 이용자 슬롯으로 전달합니다. 운영에 관리자 경로를 활성화하려면 `admin.map`과 배포 슬롯을 준비해야 합니다. [관리자 배포 절차](infra/jenkins/README.md)

---

## 4. 현재 `backend/user/` 구현 API 요약 (29개)

상세 필드 스키마는 각 도메인의 `schemas.py`와 FastAPI OpenAPI(`/docs`)를 단일 출처로 삼습니다.

| 도메인 | 라우터 파일 | 구현된 엔드포인트 |
| --- | --- | --- |
| 인증 | `backend/user/auth/router.py` | `POST /api/signup`, `POST /api/login`, `GET /api/me` |
| 카탈로그 | `backend/user/catalog/router.py` | `GET /api/categories`, `GET /api/popular-keywords`, `GET /api/channels/{channel_id}`, `POST/DELETE /api/channels/{channel_id}/follow` |
| 방송 | `backend/user/broadcast/router.py` | `GET /api/broadcasts`, `GET /api/broadcasts/{route_key}`, `POST /api/broadcasts/{route_key}/likes`, `GET /api/live/broadcasts/search` |
| 상품 | `backend/user/product/router.py` | `GET /api/products`, `GET /api/products/search`, `GET /api/products/{product_id}`, `POST /api/products`, `PUT /api/products/{product_id}` |
| 채팅 | `backend/user/chat/router.py` | `GET/POST /api/broadcasts/{route_key}/chat` |
| 커머스 | `backend/user/commerce/router.py` | `GET /api/cart`, `POST /api/cart/items`, `PATCH/DELETE /api/cart/items/{product_id}`, `GET/POST /api/orders` |
| 스튜디오 | `backend/user/studio/router.py` | `GET /api/studio/broadcasts`, `POST /api/studio/{route_key}/sessions/start`, `PATCH /api/studio/sessions/{session_id}`, `POST /api/studio/sessions/{session_id}/end` |

---

## 5. 프론트엔드 연동 현황 및 확인 원칙

- `frontend/src/features/*/api/`에는 과거 `v1` 기준 경로·응답 형식이나 브라우저 로컬 상태·데모 폴백이 남아 있는 화면이 섞여 있습니다.
- 프론트엔드와 백엔드를 연동하거나 화면 오류를 고칠 때는 **4절의 `backend/user/` 실제 엔드포인트(및 향후 `admin`·`video`·`live` 서비스)**와 프론트엔드 호출 코드를 직접 대조해 불일치를 찾고, `docs/changes/`에 계약을 정리한 뒤 수정합니다.
- 운영 화면에서 API 실패를 데모 목업 데이터로 덮지 않고, 로딩·빈 상태·오류 상태를 구분합니다.

---

## 6. 데이터 모델과 소유권 (`v2` 기준)

현재 권위 있는 스키마는 [backend/user/sql/001_schema.sql](backend/user/sql/001_schema.sql)의 **16개 테이블**입니다.

| 도메인 | 테이블 (`001_schema.sql`) | 향후 분리 대상 DB(안) |
| --- | --- | --- |
| 회원 · 계정 | `users` | `enshora_user` (관리자 계정은 `enshora_admin` 분리 검토) |
| 카탈로그 · 검색어 | `categories`, `channels`, `channel_follows`, `popular_keywords` | `enshora_user` |
| 상품 | `products` | `enshora_user` (상세·검색은 MongoDB/ES 확장) |
| 방송 · 스튜디오 | `broadcasts`, `broadcast_tags`, `broadcast_products`, `broadcast_likes`, `studio_sessions` | `enshora_live` / `enshora_video` / `enshora_user` 경계 확정 필요 |
| 채팅 | `chat_messages` | `enshora_live` 또는 파이프라인 저장소 검토 |
| 커머스 | `carts`, `cart_items`, `orders`, `order_items` | `enshora_user` |

- **주의**: [scripts/crawlers/storage.py](scripts/crawlers/storage.py)가 `products`와 `broadcast_products`를 직접 읽고 씁니다. 상품·방송 연결 테이블을 변경할 때는 크롤러 테스트도 반드시 함께 검증해야 합니다.
- **주의**: [docs/01-service-rdb-boundaries.md](docs/01-service-rdb-boundaries.md)와 [scripts/db/](scripts/db/README.md)는 `v1` 테이블명 기준으로 작성된 참고 설계입니다. 실제 4개 DB 분리는 `v2` 16테이블 기준으로 새 변경 `PLAN.md`에 계약과 롤백 절차를 정리하고 팀에 공유한 뒤 진행합니다.

---

## 7. 인증과 권한 매트릭스

| 기능 | 현재 구현 상태 | 확정 필요 정책 |
| --- | --- | --- |
| 상품·방송·카탈로그 조회 | 비로그인 허용 | 유지 |
| 채널 팔로우 · 좋아요 · 채팅 작성 · 장바구니 · 주문 | `CurrentUser` 로그인 필수 | 유지 |
| 상품 등록·수정 (`POST /api/products`, `PUT /api/products/{product_id}`) | **인증 없음** | 관리자/판매자 권한 필수 여부 확정 필요 |
| 스튜디오 세션 제어 (`/api/studio/*`) | **인증 없음** | 송출자/관리자 인증 및 소유권 검증 여부 확정 필요 |
| 관리자 로그인·가입 (`/api/admin*`) | `POST /api/admin`, `POST /api/admin/signup`, `GET /api/admin/me` 구현 | `X-Admin-Signup-Key`로 가입을 제어하고, 독립 JWT와 `admin_accounts`의 활성 관리자 역할을 확인 |

관리자 조회는 `GET /api/admin/dashboard`, `/api/admin/products`, `/api/admin/broadcasts`, `/api/admin/orders`를 제공합니다. 세 목록은 `after_id`와 `limit`으로 페이지를 조회하고, 별도 `ADMIN_SOURCE_DATABASE_URL`을 지정하면 원본 DB에서 읽습니다. 대시보드는 관리자 DB에 적재한 Kafka CDC 투영값을 읽습니다. 결제 완료 매출은 `orders.status = 'paid'`인 `total_amount` 합계이며, 채팅·좋아요는 엔티티별 최신 상태로 집계합니다. `admin_realtime_offsets`의 토픽·파티션별 checkpoint를 projection 갱신과 같은 트랜잭션에서 기록하고, 그 뒤 Kafka offset을 커밋합니다. 관리자 DB와 원본 DB는 팀 환경에서 `enshora_admin`과 `enshora`입니다. 운영 worker와 5초 이내 반영은 Jenkins 배포 및 실제 이벤트 검증 후 완료로 표시합니다. [전환 계획](docs/changes/006-msa-admin-service/PLAN.md), [Kafka 구현 계획](docs/changes/009-admin-kafka-realtime-dashboard/PLAN.md)

---

## 8. 인프라 · 파이프라인 · 비기능 기준

- **인프라 IP 맵 및 구축 순서**: [infra/README.md](infra/README.md) 기준 (`192.168.0.0/24`)
- **무중단 배포 원칙**: [docs/02-live-zero-downtime-deploy.md](docs/02-live-zero-downtime-deploy.md) · [infra/jenkins/README.md](infra/jenkins/README.md)
- **데이터 파이프라인**: [pipeline/README.md](pipeline/README.md)
  - Kafka Connect (`kafka-01:8083`): Debezium MariaDB `3.8.0.Final` → `enshora.catalog.product.v1` → MongoDB Sink `3.2.0`(`$set` 부분 업데이트·삭제) + Confluent ES Sink `16.0.1`(HTTPS ES 9.6 색인·삭제) E2E 검증 완료 (기존 `pipeline/mongodb/` Python 컨슈머 대체)
  - 관리자 실시간 projection worker 코드와 systemd/Jenkins 설정은 [docs/kafka/admin.md](docs/kafka/admin.md)에 정리했습니다. 운영 소비·5초 목표 검증은 대기 중입니다.
  - `pipeline/logstash/`: Kafka → stdout 테스트 설정(향후 제거 예정)
  - Hadoop · Spark: `pipeline/` 아래 역할별 잡으로 추가 예정
- **성능 벤치마크 기준(참고치)**: [docs/05-load-tests.md](docs/05-load-tests.md)
  - 라이브 송출: P2P 8명(송출 CPU 99.6%, 11 FPS) → MediaMTX 20명(CPU 23.1%, 30 FPS)
  - 상품 검색(20만 건, 동시 50): MariaDB 158.3 RPS (P95 650ms) → Elasticsearch 792.4 RPS (P95 97ms)
- **디자인 시스템 기준**: [docs/04-design-system.md](docs/04-design-system.md) · [frontend/DESIGN.md](frontend/DESIGN.md)
