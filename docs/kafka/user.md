# Kafka 가이드 — 회원·상품·주문 서비스 (`backend/user/`)

- **대상 담당자**: 서비스 백엔드 (전희정)
- **서비스 포트 / 전용 DB**: `user:8000` / `enshora_user`
- **전체 요약**: [docs/kafka/README.md](README.md)

---

## 1. 한눈에 보는 내 서비스의 Kafka 역할

- **내가 발행(원본 DB → Debezium CDC)**: 상품(`products`), 상품 조회(`product_views`), 주문(`orders`), 주문 상품(`order_items`)
- **내가 직접 발행(User API → Kafka)**: 검색 이벤트(`enshora.catalog.search-event.v1`)
- **내가 구독(읽기 전용 조회본·검색/상세)**:
  - 방송 목록·검색용 로컬 조회본(`broadcast_catalog`)
  - MongoDB 상품 상세 동기화, Elasticsearch 상품·방송 검색 색인
- **Kafka에 보내지 않는 테이블**: `users`(비밀번호 해시 포함), `carts`, `cart_items`, `popular_keywords`

---

## 2. 내가 소유·발행하는 토픽 (Debezium CDC)

아래 원본 테이블의 변경은 **MariaDB 커밋 → Debezium CDC**로 발행합니다.
크롤러의 내부 User API는 `enshora_user.products`에 커밋합니다. 기존 `enshora-mariadb-source`는 v1을, `enshora-user-mariadb-source`는 `enshora_user`의 v2를 발행합니다. [User 커넥터 예시](../../backend/user/sync/connector.example.json)는 v2 계약이며, 적용 절차는 아래에 있습니다.

| 토픽명 | 원본 테이블 | 메시지 키 | 파티션 | 정리 정책 | 누구에게 가나 |
| --- | --- | --- | :---: | --- | --- |
| `enshora.catalog.product.v1` | 기존 User source `products` | `product_id` (`id`) | 2 | `compact` | 기존 검색 호환 |
| `enshora.catalog.product.v2` | MSA User source `products` | `product_id` (`id`) | 2 | `compact` | MSA MongoDB·ES sink, Admin 실시간·목록, `live` 상품 조회본 |
| `enshora.commerce.order.v1` | 기존 User source `orders` | `order_id` (`id`) | 2 | `delete` (7일) | 이전 Admin 릴리스 롤백용 |
| `enshora.commerce.order-item.v1` | 기존 User source `order_items` | `order_id` | 1 | `delete` (7일) | 이전 Admin 릴리스 롤백용 |
| `enshora.commerce.order.v2` | MSA User source `orders` | `order_id` (`id`) | 2 | `delete` (7일) | Spark Gold, Admin 실시간·목록 |
| `enshora.catalog.product-view.v2` | MSA User source `product_views` | `id` | 1 | `delete` (7일) | Spark 방송별 상품 조회 집계 |
| `enshora.commerce.order-item.v2` | MSA User source `order_items` | `order_id` | 1 | `delete` (7일) | Spark Gold, Admin 실시간 |

### 키를 이렇게 잡은 이유
- **`product_id`**: 같은 상품의 가격/재고 수정이 항상 같은 파티션에 들어가 **구버전 가격이 최신 가격을 덮어쓰는 사고**를 막습니다.
- **`order_id`**: 각 토픽 내부에서 주문 단위로 순서가 지켜집니다(`order.v2`에서는 `pending` → `cancelled` 또는 `paid` → `refunded` 순서, `order-item.v2`에서는 동일 주문 품목이 한 파티션에 모임). 단, **서로 다른 두 토픽(`order.v2` vs `order-item.v2`) 간 도착 순서는 보장되지 않으므로** 컨슈머(Admin·Spark)는 어느 쪽이 먼저 와도 처리할 수 있어야 합니다.
  - `order_items`는 테이블 PK가 아니라 **`order_id`를 키**로 쓰도록 Debezium `message.key.columns`를 지정합니다(예: `.*order_items:order_id` — 단일 `enshora`에서 `enshora_user`로 DB가 바뀌어도 키 컬럼은 동일하게 유지).

### User 운영 전환 · v2 토픽과 커넥터

| 토픽 | 원본 (`enshora_user`) | 키 | 파티션 | 보관 |
| --- | --- | --- | ---: | --- |
| `enshora.catalog.product.v2` | `products` | `id` | 2 | `compact`, 삭제표시 7일 |
| `enshora.commerce.order.v2` | `orders` | `id` | 2 | `delete`, 7일 |
| `enshora.catalog.product-view.v2` | `product_views` | `id` | 1 | `delete`, 7일 |
| `enshora.commerce.order-item.v2` | `order_items` | `order_id` | 1 | `delete`, 7일 |

- `bash infra/kafka/create-topics.sh user-v2`는 `kafka-01`에서 저장소 루트를 기준으로 RF 1의 네 토픽을 생성하는 명령입니다. 적용 후 파티션·보관 정책을 대조합니다.
- [Debezium 소스](../../backend/user/sync/connector.example.json)는 `enshora_user`의 네 테이블만 읽고 키·스키마·삭제 이벤트를 유지합니다. 전용 테이블 0건과 복제 서버 ID 미사용을 확인한 뒤 `no_data`로 먼저 시작할 수 있습니다. 기존 발행을 비운 뒤 공용 소스의 `table.include.list`에서 `enshora.products`, `enshora.orders`, `enshora.order_items`만 제거합니다.
- [Elasticsearch Sink](../../backend/user/sync/product-es-sink.example.json)는 새 상품 토픽을 동명 인덱스 `enshora.catalog.product.v2`에 씁니다. 검색 읽기 경로는 새 인덱스에서 상품 생성·수정·삭제 검증을 마친 뒤 전환합니다.
  - 커넥터 등록 전에 [색인 예시](../../backend/user/sync/product-es-index.example.json)로 `enshora.catalog.product.v2`를 먼저 만듭니다. 이미 만든 색인의 필드 형식은 바꿀 수 없습니다.
  - Cast는 `is_free_shipping`의 숫자와 참/거짓 값을 `boolean`으로 맞춥니다. `products` 재생성 후에는 Kafka 값 형식과 커넥터 task 상태를 확인합니다.
- [MongoDB Sink](../../backend/user/sync/product-mongodb-sink.example.json)는 새 상품 토픽만 `enshora.products`에 씁니다. 기존 `enshora-products-mongodb-sink`의 쓰기 중지와 컬렉션 0건을 확인한 뒤 신규 Sink를 등록합니다.
- 설정 예시의 `<…>` 값은 운영 등록 시 보안 저장소에서 주입합니다. 신규 Sink는 신규 토픽의 첫 이벤트를 쓰기 전에 시작해 파티션 할당을 확인합니다. Admin 주문·주문상품 소비와 Live 상품 소비는 [운영 전환 계획](../changes/007-msa-user-service/PLAN.md)에 따라 전환합니다.

---

## 3. 내가 구독하는 토픽 (컨슈머 그룹)

| 토픽명 | 컨슈머 그룹 / Connect sink | 어디에 쓰나 |
| --- | --- | --- |
| `enshora.catalog.product.v2` | `enshora-user-products-mongodb-sink-v2` | MongoDB `enshora.products` 상품 상세 문서 upsert |
| `enshora.catalog.product.v1`<br>`enshora.live.broadcast.v1`<br>`enshora.video.asset.v1` | 기존 ES 검색 consumer / `enshora-products-es-sink` | Elasticsearch 상품·방송·영상 검색 색인 갱신 |
| `enshora.catalog.product.v2` | `enshora-user-products-es-sink-v2` | Elasticsearch 상품 검색 색인 갱신 |
| `enshora.live.broadcast.v1`<br>`enshora.live.broadcast-product.v1` | `enshora-user-broadcast-catalog-v1` | `enshora_user`의 `broadcast_catalog`·`broadcast_product_catalog` 갱신 |

> **왜 `broadcast_catalog` 조회본을 두나요?**
> User는 로컬 조회본에서 방송 제목·`route_key`·상품 연결을 읽습니다. 연결 CDC의 Kafka 키는 방송 ID이며, 조회본 행은 이벤트 본문의 연결 ID로 식별합니다.

- `backend/`에서 `python -m user.sync.broadcast_catalog`로 조회본 워커를 실행합니다. 기존 데이터가 있고 Kafka 보존 기간만으로 재구성이 어려우면 Live 쓰기를 잠시 멈추고 CDC가 최신 위치에 도달한 것을 확인합니다. [초기 조회본 SQL](../../backend/user/sql/005_bootstrap_live_catalog.sql)을 적용하고 해당 시점에 캡처한 토픽·파티션의 다음 오프셋으로 새 그룹을 초기화한 뒤 재개합니다.

---

## 4. 코드 작성·수정 시 꼭 챙길 주의사항

1. **MongoDB / ES 동기화는 Kafka Connect Sink 커넥터가 자동 처리합니다**
   - v1은 기존 검색 호환 경로에 유지하고, v2는 Live 상품 조회본이 구독하며 MSA MongoDB·ES sink가 `ExtractField$Value(field=after)` SMT로 평탄화해 자동 동기화합니다.
   - MongoDB Sink는 `UpdateOneDefaultStrategy`(`$set`) + `delete.on.null.values=true`를 사용하므로, MariaDB에서 가격·재고만 바뀌어도 MongoDB 전용 상세 필드(`detail_html` 등)가 보존되고 삭제 시 자동 제거됩니다.
2. **결제·주문 금액 검증은 절대 조회본에 의존하지 않기**
   - `order_items`의 `product_name_snapshot`, `list_price_snapshot`, `discount_rate_snapshot`은 **주문 시점의 확정 스냅샷**으로 그대로 저장해야 합니다.
   - 이 덕분에 Kafka `order-item.v2`는 **두꺼운 메시지(Fat)**를 계속 유지해도 나중에 상품 가격이 바뀌었을 때 과거 매출이 틀어지지 않습니다.
3. **두꺼운(Fat) → 얇은(Thin) 전환 시 주의**
   - `enshora.catalog.product.v1`에 갑자기 `{"id": 1001}`만 보내면 MongoDB `replace_one`이 상품 이름·가격을 다 지워버립니다.
   - Thin 알림이 필요해지면 기존 토픽을 건드리지 말고 별도 알림 토픽(`enshora.catalog.product-notification.v1`)을 추가합니다.
4. **오프셋 커밋 원칙 (`AGENTS.md`)**
   - MongoDB·ES·로컬 조회본 저장이 **성공한 것을 확인한 뒤** 오프셋을 동기 커밋합니다(`enable.auto.commit=False`).
