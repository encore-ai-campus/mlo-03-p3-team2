# SPEC.md — Enshora 시스템 명세 (`v2` 기준선)

> **이 문서의 역할**: [INTENT.md](INTENT.md)의 목표를 **현재 실제 코드(`v2`)**와 **앞으로 옮겨갈 목표 아키텍처**로 나누어 명확히 정의하는 기술 기준서입니다.
>
> - **관리 주체**: 총괄(테크리드) · 백엔드 담당자
> - **승인 게이트**: API 계약·DB 스키마·서비스 경계가 바뀔 때 기술 리뷰 후 갱신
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
| 관리자 API (`admin:8100`) | `/health`, `/api/health`만 존재 ([admin/main.py](backend/admin/main.py)) | `스타터` | 관리자 인증·계정·대시보드 집계 API |
| 영상 API (`video:8200`) | `/health`, `/api/health`만 존재 ([video/main.py](backend/video/main.py)) | `스타터` | 숏클립·다시보기 메타데이터·재생 목록 API |
| 라이브 API (`live:8000`) | `/health`, `/api/health`만 존재 ([live/main.py](backend/live/main.py)) | `스타터` | 단독 서버(`.164`) 송출·시그널링·실시간 상태·채팅 |
| 프론트엔드 (`frontend/`) | Vue 3 SPA 구현, 일부 API는 `v1` 경로·목업 혼재 | `목업`+`구현` | 모든 핵심 화면을 `v2` 실제 API와 연동 |
| RDB (MariaDB 10.11) | 단일 `enshora` DB 16테이블 ([001_schema.sql](backend/user/sql/001_schema.sql)) | `구현` | 동일 MariaDB 내 4개 논리 DB(`enshora_user`/`admin`/`video`/`live`)로 `v2` 기준 분리 |
| 검색 | MariaDB `LIKE` 검색 ([product/repository.py](backend/user/product/repository.py)) | `구현` | Elasticsearch 9.6 색인·검색 전환 |
| 실시간 영상 | 브라우저 WebRTC 코드 + MediaMTX 설정·벤치마크 | `계획` | MediaMTX(WHIP/WHEP) + `live` 서비스 연동 |
| 실시간 채팅 | `user` 서비스 REST 조회/작성 (`chat_messages` 저장) | `구현` | WebSocket 실시간 전송 정책 확정 후 연동 |
| 데이터 파이프라인 | Kafka → MongoDB 상품 컨슈머 구현 ([pipeline/mongodb/](pipeline/mongodb/README.md)), Logstash 테스트 설정 | `구현`/`계획` | 상품 이벤트 발행기 연결 + ES Python 컨슈머 + Hadoop/Spark 잡 |
| 크롤러 | `v2` 스키마(`products`, `broadcast_products`) 독립 실행 ([scripts/crawlers/](scripts/crawlers/README.md)) | `구현` | 별도 VM에서 단독 스케줄 실행 |
| 배포 (CI/CD) | HAProxy + Nginx/FastAPI Blue/Green + Jenkins (배포 전 테스트는 개발 머신 실행) | `구현` | 4개 서비스 라우팅 확장 및 PR 자동 CI 연동 |

---

## 3. 서비스 경계와 배포 위치

| 서비스 폴더 | 기본 포트 | 배포 서버 | 현재 상태 | 향후 담당 범위 |
| --- | :---: | --- | --- | --- |
| `backend/user/` | `8000` | `fastapi-01` / `fastapi-02` (Blue/Green) | 29개 API 운영 구현 | 회원 인증, 카탈로그, 상품 조회·검색, 장바구니·주문 |
| `backend/admin/` | `8100` | `fastapi-01` / `fastapi-02` (독립 `.venv`) | 스타터 | 관리자 인증·권한, 상품·방송 관리, 대시보드 집계 |
| `backend/video/` | `8200` | `fastapi-01` / `fastapi-02` (독립 `.venv`) | 스타터 | 숏클립·다시보기 메타데이터 및 재생 목록 |
| `backend/live/` | `8000` | `haproxy-01` (단독 서버 `.164`) | 스타터 | 라이브 방송 생성·상태, MediaMTX/시그널링, 실시간 채팅 |

- 현재 [infra/haproxy/haproxy.cfg](infra/haproxy/haproxy.cfg)는 `/api/*` 전체를 `user:8000` Blue/Green으로만 보냅니다. `admin`·`video`·`live` 구현 시 경로별 라우팅 규칙을 함께 추가합니다.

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

## 5. 프론트엔드 ↔ 백엔드 `v2` 계약 불일치 목록 (팀 해결 과제)

아래 항목은 **현재 프론트엔드 코드가 기대하는 API**와 **`backend/user/` 실제 구현**이 어긋나 있는 목록입니다. 세부 작업 순서는 [PLAN.md](PLAN.md)에서 팀 과제로 관리합니다.

| 과제 ID | 기능 | 프론트엔드 현재 호출 | 백엔드 `v2` 현재 제공 | 불일치 내용 |
| --- | --- | --- | --- | --- |
| **T-01** | 라이브 방송 목록 | `GET /api/live/broadcasts` (`{ items }`) | `GET /api/broadcasts` (배열) | 경로 및 응답 구조 불일치 + 실패 시 `demoBroadcasts.js` 목업 폴백 |
| **T-02** | 실시간 채팅 | WS `/api/live/broadcasts/{id}/chat` | REST `/api/broadcasts/{route_key}/chat` | 프로토콜(WS vs REST) 및 경로 불일치 |
| **T-03** | 스튜디오 송출 | `POST /api/live/broadcasts` + WS `/api/live/broadcasts/{broadcastKey}/signaling` | `POST /api/studio/{route_key}/sessions/start` | 방송 생성 vs 기존 방송 세션 시작 의미 불일치, 시그널링 미구현 |
| **T-04** | 장바구니 · 주문 | 브라우저 로컬 상태 (`useShop.js`) | `/api/cart*`, `/api/orders` 구현 완료 | 프론트엔드가 백엔드 API에 아직 미연동 |
| **T-05** | 숏클립 목록 | `GET /api/temp/shorts` | 미등록 (`broadcasts.broadcast_type='clip'` 존재) | `video` 서비스 또는 `broadcasts` 기준 계약 확정 필요 |
| **T-06** | 관리자 인증 | `POST /api/admin`, `/api/admin/signup`, `GET /api/admin/me` | 미등록 (`backend/admin/` 스타터) | `admin` 서비스 구현 및 HAProxy 라우팅 필요 |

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
- **주의**: [docs/01-service-rdb-boundaries.md](docs/01-service-rdb-boundaries.md)와 [scripts/db/](scripts/db/README.md)는 `v1` 테이블명 기준으로 작성된 참고 설계입니다. 실제 4개 DB 분리는 `v2` 16테이블 기준으로 새 변경 `SPEC.md`를 작성해 승인받은 뒤 진행합니다.

---

## 7. 인증과 권한 매트릭스

| 기능 | 현재 구현 상태 | 확정 필요 정책 |
| --- | --- | --- |
| 상품·방송·카탈로그 조회 | 비로그인 허용 | 유지 |
| 채널 팔로우 · 좋아요 · 채팅 작성 · 장바구니 · 주문 | `CurrentUser` 로그인 필수 | 유지 |
| 상품 등록·수정 (`POST/PUT /api/products`) | **인증 없음** | 관리자/판매자 권한 필수 여부 확정 필요 |
| 스튜디오 세션 제어 (`/api/studio/*`) | **인증 없음** | 송출자/관리자 인증 및 소유권 검증 여부 확정 필요 |
| 관리자 로그인·가입 (`/api/admin*`) | 미구현 | `backend/admin/` 가입키·역할 검증 정책 확정 필요 |

---

## 8. 인프라 · 파이프라인 · 비기능 기준

- **인프라 IP 맵 및 구축 순서**: [infra/README.md](infra/README.md) 기준 (`192.168.0.0/24`)
- **무중단 배포 원칙**: [docs/02-live-zero-downtime-deploy.md](docs/02-live-zero-downtime-deploy.md) · [infra/jenkins/README.md](infra/jenkins/README.md)
- **데이터 파이프라인**: [pipeline/README.md](pipeline/README.md)
  - `pipeline/mongodb/consumer.py`: Kafka `product-events` → MongoDB `enshora.products` 동기화(구현·단위 테스트 완료, 백엔드 이벤트 발행기 연동은 후속 과제)
  - `pipeline/logstash/`: Kafka → stdout 테스트 설정(향후 Elasticsearch Python 컨슈머로 대체 예정)
  - Hadoop · Spark: `pipeline/` 아래 역할별 잡으로 추가 예정
- **성능 벤치마크 기준(참고치)**: [docs/05-load-tests.md](docs/05-load-tests.md)
  - 라이브 송출: P2P 8명(송출 CPU 99.6%, 11 FPS) → MediaMTX 20명(CPU 23.1%, 30 FPS)
  - 상품 검색(20만 건, 동시 50): MariaDB 158.3 RPS (P95 650ms) → Elasticsearch 792.4 RPS (P95 97ms)
- **디자인 시스템 기준**: [docs/04-design-system.md](docs/04-design-system.md) · [frontend/DESIGN.md](frontend/DESIGN.md)
