# 01. Enshora 서비스별 RDB 설계 (`main` MSA 기준)

동일 MariaDB 10.11 서버(`db-01`, `192.168.0.169:3306`) 안에 4개 서비스별 논리 데이터베이스(`enshora_user`·`enshora_live`·`enshora_video`·`enshora_admin`)를 분리해 운영합니다. 각 FastAPI 서비스는 자신의 전용 DB 계정으로만 접속하며, 다른 서비스 DB에 직접 JOIN하거나 FK를 걸지 않습니다.

- **초기화·적용 절차**: [scripts/db/README.md](../scripts/db/README.md)
- **서비스 간 이벤트 동기화(Kafka CDC)**: [docs/kafka/README.md](kafka/README.md)
- **전체 시스템 명세**: [SPEC.md](../SPEC.md)

---

## 1. 서비스별 DB 소유권과 스키마 위치

| 서비스 | 논리 DB | 원본 테이블 | 로컬 조회본 / 보조 테이블 | 기준 DDL 경로 |
| --- | --- | --- | --- | --- |
| **User** (`:8000`) | `enshora_user` | `users`, `categories`, `popular_keywords`, `products`, `carts`, `cart_items`, `orders`, `order_items`, `product_views` (9개) | `broadcast_catalog`, `broadcast_product_catalog` (2개) | [backend/user/sql/003_user_schema.sql](../backend/user/sql/003_user_schema.sql) |
| **Live** (`:8000`, `.173`) | `enshora_live` | `broadcasts`, `broadcast_tags`, `broadcast_products`, `broadcast_likes`, `broadcast_watches`, `studio_sessions`, `chat_messages` (7개) | `category_catalog`, `product_catalog`, `chat_authors` (3개) | [backend/live/sql/001_schema.sql](../backend/live/sql/001_schema.sql) |
| **Video** (`:8200`) | `enshora_video` | `video_assets` (1개) | `broadcast_catalog` (1개) | [backend/video/sql/001_schema.sql](../backend/video/sql/001_schema.sql) |
| **Admin** (`:8100`) | `enshora_admin` | `admin_accounts`, `admin_pipeline_monitors`, `admin_analytics_reports` | `admin_realtime_*`, `admin_list_*`, `admin_analytics_results`, `admin_security_*` (Kafka 투영·Spark 집계) | [backend/admin/sql/](../backend/admin/sql/) (`001`~`010`) |

> **채널 테이블 제거**: `enshora_user`에는 `channels`·`channel_follows`·`products.channel_id`가 없고, `enshora_live`에도 `channel_id`·`channel_catalog`가 없습니다. 채널 구조는 옛 공용 `enshora` DB에만 남아 있습니다.

---

## 2. 공통 스키마 규칙

- 모든 원본 테이블은 `id` (`AUTO_INCREMENT PRIMARY KEY`), `created_at`, `updated_at` (`ON UPDATE CURRENT_TIMESTAMP(6)`) 규칙을 따릅니다.
- **ID 전역 보존**: 서비스 간 참조(`product_id`, `broadcast_id`, `order_id` 등)는 원본 서비스의 PK 값을 그대로 로컬 조회본과 Kafka 메시지에 유지합니다.
- **주문 스냅샷 보존**: `enshora_user.order_items`는 주문 시점의 `product_name_snapshot`, `list_price_snapshot`, `discount_rate_snapshot`을 저장하므로 상품 가격 변경 후에도 과거 매출 집계가 변하지 않습니다.
- **권한 분리**: 일반 회원(`enshora_user.users`, `role` 컬럼 제거)과 관리자(`enshora_admin.admin_accounts`)는 별도 DB·테이블·JWT 시크릿으로 분리합니다.

---

## 3. 서비스 간 데이터 동기화 경계 (Eventual Consistency)

DB 간 직접 조회 대신 **Debezium MariaDB CDC → Kafka → 서비스별 로컬 조회본 워커 / Sink**로 비동기 동기화합니다.

| 발행 원본 DB | Kafka 토픽 | 구독 대상 (로컬 조회본 / 저장소) |
| --- | --- | --- |
| `enshora_user` (`products`, `orders`, `order_items`) | `enshora.catalog.product.v2`, `enshora.commerce.order.v2`, `enshora.commerce.order-item.v2` | `enshora_live.product_catalog`, `enshora_admin` 대시보드·목록 투영, MongoDB/ES Sink, Spark Bronze/Gold |
| `enshora_user` (`product_views`) | `enshora.catalog.product-view.v2` | Spark Bronze → Silver에서 `view_id` 중복 제거 → Gold 방송별 상품 조회 집계 |
| `enshora_live` (`broadcasts`, `broadcast_products`, `studio_sessions`, `chat_messages`, `broadcast_likes`) | `enshora.live.broadcast.v1`, `enshora.live.broadcast-product.v1`, `enshora.live.studio-session.v1`, `enshora.live.chat.v1`, `enshora.live.like.v1` | `enshora_user.broadcast_catalog`·`broadcast_product_catalog`, `enshora_video.broadcast_catalog`, `enshora_admin` 대시보드·목록 투영, Spark Bronze/Gold |
| `enshora_live` (`broadcast_watches`) | `enshora.live.watch.v1` | Spark Gold 누적 시청 수 집계 (`browser_id` 제외) |
| `enshora_video` (`video_assets`) | `enshora.video.asset.v1` | Elasticsearch 검색 색인, Spark Bronze |

- **CDC 제외 테이블**: `users`(비밀번호 해시 포함), `carts`, `cart_items`, `popular_keywords`, `chat_authors`, 그리고 `enshora_admin` 전체 테이블(집계 재순환 방지)은 Debezium CDC에서 제외합니다.
- **카테고리 카탈로그**: 카테고리 전용 토픽이 없으므로 `enshora_live.category_catalog`는 [backend/live/sql/003_catalog.sql](../backend/live/sql/003_catalog.sql)로 동기화합니다.

---

## 4. 레거시 스키마 참고

- [backend/user/sql/001_schema.sql](../backend/user/sql/001_schema.sql)과 `002_demo_seed.sql`은 과거 공용 `enshora` 단일 DB 호환 테스트용 기준이며, 신규 구축에는 사용하지 않습니다.
- [scripts/db/001_create_service_databases.sql](../scripts/db/001_create_service_databases.sql)과 `002_migrate_legacy_enshora.sql`은 `v1` 6테이블(`live_products`, `live_broadcasts`, `live_videos`, `short_videos`) 기준의 폐기된 이관 스크립트입니다.
