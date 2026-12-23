# Enshora 최종 MariaDB 데이터 모델

이 문서는 기존 Alembic `20261219_enshora_schema`를 기준으로 한 MariaDB 목표 모델이다. 현재 운영 DB에는 환경별 적용 리비전을 확인해야 한다.

- [MariaDB SQL 초안](../backend/docs/enshora-mariadb-draft.sql)
- [기존과 목표 비교](#1-기존과-목표-비교)
- [MariaDB 컬럼·PK·FK](#2-mariadb-컬럼pkfk)

## 1. 기존과 목표 비교

| 테이블 | 구분 | 기존 | 목표와 사유 |
| --- | --- | --- | --- |
| [`users`](#users) | 기존 | 기존 `users.role`로 관리자 구분 | 유지. `login_id`, `email` 각각 고유. `role`은 `user` 또는 `admin`. |
| [`live_broadcasts`](#live_broadcasts) | 기존 | 방송 키·제목·편성 및 시작/종료 시각 | 유지. `broadcast_key` 고유. |
| [`live_videos`](#live_videos) | 수정안 | 영상 메타데이터·처리 상태는 있으나 원본 파일·공개 컬럼 없음 | 영상 관리용 파일명·저장 키·크기·설명·공개 여부 추가안. `playback_type` 허용값은 `live`, `recorded`, `replay`. 기존 공개 상태는 백필. |
| [`live_highlights`](#live_highlights) | 기존 | 영상 내 시작·종료 구간 | 유지. 종료 위치 > 시작 위치. `reason`은 `viewer_peak` 또는 `product_detail`. |
| [`live_broadcast_likes`](#live_broadcast_likes) | 기존 | 방송·사용자 좋아요 연결 | 유지. `UNIQUE(broadcast_id, user_id)`. |
| [`live_products`](#live_products) | 수정 | `broadcast_id` 필수. `broadcast_id`와 `broadcast_key` 동시 저장. 전역·방송별 상품 키 고유 제약 적용 | `broadcast_id`를 선택값으로 바꿔 미편성 상품도 등록. 관리자는 전체 상품 목록에서 골라 방송별 편성 행 생성. 대표·순서·노출 컬럼 추가. `broadcast_key` 및 전역 `UNIQUE(product_key)` 제거, 복합 `UNIQUE(broadcast_id, product_key)` 유지. |
| [`live_view_sessions`](#live_view_sessions) | 기존 | 영상별 시청 세션 | 유지. 집계 시청자 식별에는 사용자 또는 가명 시청자 키를 사용. |
| [`live_view_events`](#live_view_events) | 조건부 수정 | 시청 세션의 상품 상세 열기·구매 진입·재생 진행 | `UNIQUE(view_session_id, client_event_key)` 유지. 장바구니 퍼널 확정 시 `event_type` CHECK에 `cart_add` 추가. 상품 이벤트에는 상품 ID, 재생 진행에는 오프셋과 시청 시간 증가분 필수. |
| [`chat_messages`](#chat_messages) | 기존 | 채팅 본문·작성자 가명·감성 분석 결과 | 유지. `sentiment_label`은 `positive`, `neutral`, `negative`. 미분석은 NULL. |
| [`orders`](#orders) | 기존 | 주문·결제 및 선택 구매 이벤트 연결 | 유지. `order_number`와 `(payment_provider, provider_payment_ref)` 각각 고유. 실제 연동 전 결제사 값은 NULL 허용. |
| [`order_items`](#order_items) | 기존 | 주문 시점 상품명·단가와 수량 | 유지. `quantity > 0`, `unit_price >= 0`. 구매 시점 데이터를 보존. |
| [`ingredients`](#ingredients) | 기존 | 표준 재료명·정규화 이름 | 유지. `normalized_name` 고유. |
| [`refrigerator_photos`](#refrigerator_photos) | 기존 | 사진 저장 키·인식 상태 | 유지. `storage_key` 고유. |
| [`fridge_items`](#fridge_items) | 수정 | `refrigerator_items`. 사용자·재료 조합 일반 인덱스와 `expires_on` 보유. 직접 등록 API는 JSON 저장 | 테이블명 변경, `UNIQUE(user_id, ingredient_id)` 적용, `expires_on` 제거. 보관 위치는 화면용 추가안. JSON API 전환 시 기존 UUID와 중복 행 이관 규칙 필요. |
| [`recipes`](#recipes) | 수정 | 레시피 제목·조리 순서·출처·소유자 | `source_recipe_id`와 비공개 기본값의 `is_public` 추가. `UNIQUE(source_type, source_recipe_id)`. `mfds` 원본 ID는 NULL·빈 값·공백만 있는 값 금지. 화면 표시 컬럼은 추가안. |
| [`recipe_ingredients`](#recipe_ingredients) | 수정안 | 레시피·표준 재료·수량·단위·필수 여부 | `UNIQUE(recipe_id, ingredient_id)` 유지. `source_ingredient_name`은 검수 화면용 추가안. |
| [`ingredient_products`](#ingredient_products) | 신규 | 없음 | `UNIQUE(ingredient_id, live_product_id)`. 부족 재료의 상품을 조회하고 방송은 상품의 `broadcast_id`로 조인. |
| [`recipe_live_products`](#recipe_live_products) | 제거 후보 | 레시피에 상품 직접 연결 | `UNIQUE(recipe_id, live_product_id)`. 현재는 보존하며 완성품·밀키트 직접 지정 기능과 기존 데이터를 확인한 뒤 결정. |
| [`user_preferences`](#user_preferences) | 조건부 | 선호도 테이블 없음 | 개인화에 쓰는 수집 항목 확정 시 추가. `user_id` 고유. 아래 선호 컬럼은 후보. |
| [`carts`](#carts) | 조건부 | 없음 | 기기 간 장바구니 상태 유지가 필요할 때 추가. `user_id` 고유. |
| [`cart_items`](#cart_items) | 조건부 | 없음 | 장바구니 DB 사용 시 추가. `UNIQUE(cart_id, live_product_id)`, `quantity > 0`. |

상품의 현재 소개 여부 `is_pinned`와 레시피 검수자·시각은 운영 요건 확정 후 추가한다. 대표상품 개수 제한도 정책이 정해진 뒤 제약을 적용한다. 미편성 사전 영상이 필요하면 `recorded` 유형에 한해 방송 FK의 NULL 허용을 검토한다.

## 2. MariaDB 컬럼·PK·FK

**필수**는 `NOT NULL`, **선택**은 `NULL` 허용이다. **—**는 별도 기본값 또는 키가 없다는 뜻이다. 조건부 테이블은 기능 채택 시 아래 구조로 추가하며, 추가안 컬럼은 적용이 확정되면 마이그레이션을 작성한다.

### `users`

기존 · 유지. `login_id`, `email` 각각 고유. `role`은 `user` 또는 `admin`.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT` | 필수 | 자동 증가 | PK | — |
| `login_id` | `VARCHAR(50)` | 필수 | — | — | — |
| `password_hash` | `VARCHAR(255)` | 필수 | — | — | — |
| `email` | `VARCHAR(254)` | 필수 | — | — | — |
| `role` | `VARCHAR(10)` | 필수 | `'user'` | — | — |
| `is_active` | `BOOLEAN` | 필수 | `TRUE` | — | — |
| `created_at` | `DATETIME` | 필수 | `CURRENT_TIMESTAMP` | — | — |
| `updated_at` | `DATETIME` | 필수 | `CURRENT_TIMESTAMP` | — | 행 갱신 시 자동 갱신 |

### `live_broadcasts`

기존 · 유지. `broadcast_key` 고유.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `broadcast_key` | `VARCHAR(50)` | 필수 | — | — | — |
| `title` | `VARCHAR(200)` | 필수 | — | — | — |
| `scheduled_at` | `DATETIME(6)` | 선택 | `NULL` | — | — |
| `started_at` | `DATETIME(6)` | 선택 | `NULL` | — | — |
| `ended_at` | `DATETIME(6)` | 선택 | `NULL` | — | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `live_videos`

수정안 · 영상 관리용 파일명·저장 키·크기·설명·공개 여부 추가안. `playback_type` 허용값은 `live`, `recorded`, `replay`. 기존 공개 상태는 백필.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `broadcast_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `live_broadcasts.id` | — |
| `title` | `VARCHAR(200)` | 필수 | — | — | — |
| `playback_type` | `VARCHAR(20)` | 필수 | — | — | — |
| `status` | `VARCHAR(20)` | 필수 | — | — | 처리 상태 |
| `playback_ref` | `VARCHAR(2048)` | 선택 | `NULL` | — | MediaMTX 등 재생 참조 |
| `thumbnail_url` | `VARCHAR(2048)` | 선택 | `NULL` | — | — |
| `published_at` | `DATETIME(6)` | 선택 | `NULL` | — | — |
| `duration_ms` | `INT UNSIGNED` | 선택 | `NULL` | — | 영상 길이(ms) |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |
| `original_filename` | `VARCHAR(255)` | 선택 | `NULL` | — | 추가안 |
| `storage_key` | `VARCHAR(512)` | 선택 | `NULL` | — | 추가안 |
| `file_size_bytes` | `BIGINT UNSIGNED` | 선택 | `NULL` | — | 추가안 |
| `description` | `TEXT` | 선택 | `NULL` | — | 추가안 |
| `is_public` | `BOOLEAN` | 필수 | `FALSE` | — | 추가안 · 기존 공개 영상 백필 필요 |

### `live_highlights`

기존 · 유지. 종료 위치 > 시작 위치. `reason`은 `viewer_peak` 또는 `product_detail`.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `video_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `live_videos.id` | — |
| `title` | `VARCHAR(200)` | 필수 | — | — | — |
| `start_offset_ms` | `INT UNSIGNED` | 필수 | — | — | — |
| `end_offset_ms` | `INT UNSIGNED` | 필수 | — | — | — |
| `reason` | `VARCHAR(24)` | 필수 | — | — | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `live_broadcast_likes`

기존 · 유지. `UNIQUE(broadcast_id, user_id)`.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `broadcast_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `live_broadcasts.id` | — |
| `user_id` | `BIGINT` | 필수 | — | FK → `users.id` | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `live_products`

수정 · `broadcast_id`는 선택값으로 바꾼다. 관리자의 전체 상품 선택 목록은 `broadcast_id IS NULL`인 카탈로그 상품에서 조회한다. 방송에 상품을 선택하면 원본 상품을 목록에 둔 채, 해당 방송 ID를 가진 편성 행을 생성한다. 같은 상품을 다른 방송에도 편성할 수 있으며, 대표 여부·표시 순서·노출 상태는 편성 행에서 관리한다.

기존 상품 조회와 적재 코드의 전환 뒤 상품의 `broadcast_key`를 제거한다. 전역 `UNIQUE(product_key)`를 제거하고 복합 `UNIQUE(broadcast_id, product_key)`를 유지해 같은 방송 안의 중복을 막는다. 카탈로그 상품의 선택·수정은 `id`, 방송 편성 상품은 `id` 또는 `(broadcast_id, product_key)`로 식별한다. 기존 편성 상품 중 재사용할 상품은 전환 시 카탈로그 목록에 등록한다.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `INT` | 필수 | 자동 증가 | PK | — |
| `broadcast_id` | `BIGINT UNSIGNED` | 선택 | `NULL` | FK → `live_broadcasts.id` | NULL이면 카탈로그 상품. 값이 있으면 해당 방송 편성 상품 |
| `product_key` | `VARCHAR(50)` | 필수 | — | — | `broadcast_id`와 복합 UNIQUE. 방송 간 재사용 가능 |
| `name` | `VARCHAR(160)` | 필수 | — | — | — |
| `description` | `TEXT` | 선택 | `NULL` | — | — |
| `image_url` | `VARCHAR(2048)` | 선택 | `NULL` | — | 상품 이미지 참조 |
| `price` | `INT` | 필수 | — | — | 판매가 |
| `created_at` | `DATETIME` | 필수 | `now()` | — | — |
| `updated_at` | `DATETIME` | 필수 | `now()` | — | 기존 DDL에는 자동 갱신 절 없음 |
| `is_featured` | `BOOLEAN` | 필수 | `FALSE` | — | 추가 · 관리자 대표상품 지정 |
| `display_order` | `INT UNSIGNED` | 필수 | `0` | — | 추가 · 방송 내 상품 정렬 |
| `is_listed` | `BOOLEAN` | 필수 | `TRUE` | — | 추가 · 비노출 시 주문 참조 보존 |

### `live_view_sessions`

기존 · 유지. 집계 시청자 식별에는 사용자 또는 가명 시청자 키를 사용.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `video_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `live_videos.id` | — |
| `viewer_key` | `VARCHAR(64)` | 필수 | — | — | 가명 시청자 키 |
| `user_id` | `BIGINT` | 선택 | `NULL` | FK → `users.id` | — |
| `entry_source` | `VARCHAR(100)` | 선택 | `NULL` | — | 방송 입장 경로 |
| `joined_at` | `DATETIME(6)` | 필수 | — | — | — |
| `last_seen_at` | `DATETIME(6)` | 필수 | — | — | — |
| `left_at` | `DATETIME(6)` | 선택 | `NULL` | — | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `live_view_events`

조건부 수정 · `UNIQUE(view_session_id, client_event_key)` 유지. 장바구니 퍼널 확정 시 `event_type` CHECK에 `cart_add` 추가. 상품 이벤트에는 상품 ID, 재생 진행에는 오프셋과 시청 시간 증가분 필수.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `view_session_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `live_view_sessions.id` | — |
| `live_product_id` | `INT` | 선택 | `NULL` | FK → `live_products.id` | 상품 이벤트에서 필수 |
| `event_type` | `VARCHAR(32)` | 필수 | — | — | — |
| `occurred_at` | `DATETIME(6)` | 필수 | — | — | — |
| `playback_offset_ms` | `INT UNSIGNED` | 선택 | `NULL` | — | 재생 위치(ms) |
| `watch_delta_ms` | `INT UNSIGNED` | 선택 | `NULL` | — | 늘어난 시청 시간(ms) |
| `client_event_key` | `VARCHAR(64)` | 필수 | — | — | 재전송 중복 방지 키 |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `chat_messages`

기존 · 유지. `sentiment_label`은 `positive`, `neutral`, `negative`. 미분석은 NULL.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `video_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `live_videos.id` | — |
| `author_alias` | `VARCHAR(80)` | 필수 | — | — | 작성자 가명 |
| `body` | `TEXT` | 필수 | — | — | — |
| `sent_at` | `DATETIME(6)` | 필수 | — | — | — |
| `playback_offset_ms` | `INT UNSIGNED` | 선택 | `NULL` | — | — |
| `sentiment_label` | `VARCHAR(16)` | 선택 | `NULL` | — | — |
| `analyzed_at` | `DATETIME(6)` | 선택 | `NULL` | — | 감성 분류 시각 |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `orders`

기존 · 유지. `order_number`와 `(payment_provider, provider_payment_ref)` 각각 고유. 실제 연동 전 결제사 값은 NULL 허용.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `user_id` | `BIGINT` | 필수 | — | FK → `users.id` | — |
| `checkout_event_id` | `BIGINT UNSIGNED` | 선택 | `NULL` | FK → `live_view_events.id` | 전환 귀속용 구매 진입 이벤트 |
| `order_number` | `VARCHAR(64)` | 필수 | — | — | — |
| `status` | `VARCHAR(20)` | 필수 | — | — | — |
| `currency` | `CHAR(3)` | 필수 | — | — | — |
| `paid_at` | `DATETIME(6)` | 선택 | `NULL` | — | — |
| `payment_provider` | `VARCHAR(32)` | 선택 | `NULL` | — | — |
| `provider_payment_ref` | `VARCHAR(128)` | 선택 | `NULL` | — | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `order_items`

기존 · 유지. `quantity > 0`, `unit_price >= 0`. 구매 시점 데이터를 보존.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `order_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `orders.id` | — |
| `live_product_id` | `INT` | 필수 | — | FK → `live_products.id` | — |
| `product_name` | `VARCHAR(200)` | 필수 | — | — | 구매 시점 상품명 |
| `quantity` | `INT UNSIGNED` | 필수 | — | — | — |
| `unit_price` | `DECIMAL(12,2)` | 필수 | — | — | 구매 시점 단가 |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `ingredients`

기존 · 유지. `normalized_name` 고유.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `name` | `VARCHAR(120)` | 필수 | — | — | — |
| `normalized_name` | `VARCHAR(120)` | 필수 | — | — | 표준 재료 비교 키 |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `refrigerator_photos`

기존 · 유지. `storage_key` 고유.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `user_id` | `BIGINT` | 필수 | — | FK → `users.id` | — |
| `storage_key` | `VARCHAR(512)` | 필수 | — | — | — |
| `status` | `VARCHAR(20)` | 필수 | — | — | — |
| `recognized_at` | `DATETIME(6)` | 선택 | `NULL` | — | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `fridge_items`

수정 · 테이블명 변경 및 `UNIQUE(user_id, ingredient_id)` 적용. 보관 위치는 화면용 추가안. JSON API 전환 시 기존 UUID와 중복 행 이관 규칙 필요.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `user_id` | `BIGINT` | 필수 | — | FK → `users.id` | — |
| `ingredient_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `ingredients.id` | — |
| `source_photo_id` | `BIGINT UNSIGNED` | 선택 | `NULL` | FK → `refrigerator_photos.id` | 사진 등록 원본 |
| `quantity` | `DECIMAL(10,3)` | 선택 | `NULL` | — | — |
| `unit` | `VARCHAR(20)` | 선택 | `NULL` | — | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |
| `storage_location` | `VARCHAR(30)` | 선택 | `NULL` | — | 추가안 |

### `recipes`

수정 · `source_recipe_id`와 비공개 기본값의 `is_public` 추가. `UNIQUE(source_type, source_recipe_id)`. `mfds` 원본 ID는 NULL·빈 값·공백만 있는 값 금지. 화면 표시 컬럼은 추가안.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `title` | `VARCHAR(200)` | 필수 | — | — | — |
| `instructions` | `TEXT` | 필수 | — | — | 조리 순서 |
| `source_type` | `VARCHAR(20)` | 필수 | — | — | — |
| `owner_user_id` | `BIGINT` | 선택 | `NULL` | FK → `users.id` | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |
| `source_recipe_id` | `VARCHAR(100)` | 조건부 | `NULL` | — | 추가 · 식약처 원본 ID 필수 |
| `is_public` | `BOOLEAN` | 필수 | `FALSE` | — | 추가 · 검수 후 공개 |
| `description` | `TEXT` | 선택 | `NULL` | — | 추가안 |
| `category` | `VARCHAR(50)` | 선택 | `NULL` | — | 추가안 |
| `cook_time_minutes` | `INT UNSIGNED` | 선택 | `NULL` | — | 추가안 |
| `servings` | `SMALLINT UNSIGNED` | 선택 | `NULL` | — | 추가안 |
| `image_url` | `VARCHAR(2048)` | 선택 | `NULL` | — | 추가안 |

### `recipe_ingredients`

수정안 · `UNIQUE(recipe_id, ingredient_id)` 유지. `source_ingredient_name`은 검수 화면용 추가안.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `recipe_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `recipes.id` | — |
| `ingredient_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `ingredients.id` | — |
| `quantity` | `DECIMAL(10,3)` | 선택 | `NULL` | — | — |
| `unit` | `VARCHAR(20)` | 선택 | `NULL` | — | — |
| `is_required` | `BOOLEAN` | 필수 | — | — | 보유·부족 비교 대상 여부 |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |
| `source_ingredient_name` | `VARCHAR(255)` | 선택 | `NULL` | — | 추가안 · 검수용 출처 재료명 |

### `ingredient_products`

신규 · `UNIQUE(ingredient_id, live_product_id)`. 부족 재료의 상품을 조회하고 방송은 상품의 `broadcast_id`로 조인.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |
| `ingredient_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `ingredients.id` | 표준 재료 |
| `live_product_id` | `INT` | 필수 | — | FK → `live_products.id` | 방송에 편성된 상품 |

### `recipe_live_products`

제거 후보 · `UNIQUE(recipe_id, live_product_id)`. 현재는 보존하며 완성품·밀키트 직접 지정 기능과 기존 데이터를 확인한 뒤 결정.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `recipe_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `recipes.id` | — |
| `live_product_id` | `INT` | 필수 | — | FK → `live_products.id` | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |

### `user_preferences`

조건부 · 개인화에 쓰는 수집 항목 확정 시 추가. `user_id` 고유. 아래 선호 컬럼은 후보.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |
| `user_id` | `BIGINT` | 필수 | — | FK → `users.id` | 사용자당 한 행 |
| `dietary_habit` | `VARCHAR(30)` | 선택 | `NULL` | — | 수집 후보 · 식습관 |

### `carts`

조건부 · 기기 간 장바구니 상태 유지가 필요할 때 추가. `user_id` 고유.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |
| `user_id` | `BIGINT` | 필수 | — | FK → `users.id` | 사용자당 활성 장바구니 한 행 |

### `cart_items`

조건부 · 장바구니 DB 사용 시 추가. `UNIQUE(cart_id, live_product_id)`, `quantity > 0`.

| 컬럼명 | MariaDB 타입 | 필수 여부 | 기본값 | PK · FK | 비고 |
| --- | --- | --- | --- | --- | --- |
| `id` | `BIGINT UNSIGNED` | 필수 | 자동 증가 | PK | — |
| `created_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | — |
| `updated_at` | `DATETIME(6)` | 필수 | `CURRENT_TIMESTAMP(6)` | — | 행 갱신 시 자동 갱신 |
| `cart_id` | `BIGINT UNSIGNED` | 필수 | — | FK → `carts.id` | 활성 장바구니 |
| `live_product_id` | `INT` | 필수 | — | FK → `live_products.id` | 담은 상품 |
| `quantity` | `INT UNSIGNED` | 필수 | — | — | 수량 0 초과 |

초기 시연 레시피는 방울토마토 → 제철 방울토마토, 양송이버섯 → 갈색 양송이버섯을 실제 상품 행과 연결하고 관리자 검수 전 비공개로 둔다. 방송 내 상품 조회에는 `(broadcast_id, is_featured DESC, display_order, id)` 인덱스를 후보로 둔다. 노출 조건이 추가된 실제 쿼리의 실행 계획은 다시 확인한다.
