# Kafka 가이드 — 회원·상품·주문 서비스 (`backend/user/`)

- **대상 담당자**: 서비스 백엔드 (전희정)
- **서비스 포트 / 향후 DB**: `user:8000` / `enshora_user`
- **전체 요약**: [docs/kafka/README.md](README.md)

---

## 1. 한눈에 보는 내 서비스의 Kafka 역할

- **내가 발행(원본 DB → Debezium CDC)**: 상품(`products`), 주문(`orders`), 주문 상품(`order_items`)
- **내가 구독(읽기 전용 조회본·검색/상세)**:
  - 방송 목록·검색용 로컬 조회본(`broadcast_catalog`)
  - MongoDB 상품 상세 동기화, Elasticsearch 상품·방송 검색 색인
- **Kafka에 보내지 않는 테이블**: `users`(비밀번호 해시 포함), `carts`, `cart_items`, `popular_keywords`, `channel_follows`

---

## 2. 내가 소유·발행하는 토픽 (Debezium CDC)

FastAPI에서 Kafka 프로듀서를 직접 호출하지 않고, **MariaDB 커밋 → Debezium CDC**로 자동 발행합니다.
크롤러(`scripts/crawlers/storage.py`)가 `products`에 직접 INSERT/UPDATE해도 binlog에서 자동으로 잡힙니다.

| 토픽명 | 원본 테이블 | 메시지 키 | 파티션 | 정리 정책 | 누구에게 가나 |
| --- | --- | --- | :---: | --- | --- |
| `enshora.catalog.product.v1` | `products` | `product_id` (`id`) | 2 | `compact` | MongoDB, ES, Spark, `live` |
| `enshora.commerce.order.v1` | `orders` | `order_id` (`id`) | 2 | `delete` (7일) | Spark, Admin 실시간 |
| `enshora.commerce.order-item.v1` | `order_items` | `order_id` | 1 | `delete` (7일) | Spark, Admin 실시간 |

### 키를 이렇게 잡은 이유
- **`product_id`**: 같은 상품의 가격/재고 수정이 항상 같은 파티션에 들어가 **구버전 가격이 최신 가격을 덮어쓰는 사고**를 막습니다.
- **`order_id`**: 각 토픽 내부에서 주문 단위로 순서가 지켜집니다(`order.v1`에서는 `pending` → `paid` → `cancelled` 순서, `order-item.v1`에서는 동일 주문 품목이 한 파티션에 모임). 단, **서로 다른 두 토픽(`order.v1` vs `order-item.v1`) 간 도착 순서는 보장되지 않으므로** 컨슈머(Admin·Spark)는 어느 쪽이 먼저 와도 처리할 수 있어야 합니다.
  - `order_items`는 테이블 PK가 아니라 **`order_id`를 키**로 쓰도록 Debezium `message.key.columns`를 지정합니다(예: `.*order_items:order_id` — 단일 `enshora`에서 `enshora_user`로 DB가 바뀌어도 키 컬럼은 동일하게 유지).

---

## 3. 내가 구독하는 토픽 (컨슈머 그룹)

| 토픽명 | 컨슈머 그룹 ID | 어디에 쓰나 |
| --- | --- | --- |
| `enshora.catalog.product.v1` | `enshora-products-mongodb` | MongoDB `enshora.products` 상품 상세 문서 upsert |
| `enshora.catalog.product.v1`<br>`enshora.live.broadcast.v1`<br>`enshora.video.asset.v1` | `enshora-es-search-v1` | Elasticsearch 상품·방송·영상 검색 색인 갱신 |
| `enshora.live.broadcast.v1`<br>`enshora.live.broadcast-product.v1`<br>`enshora.video.asset.v1` | `enshora-user-broadcast-catalog-v1` | MSA 분리 후 `enshora_user` 내부에 `broadcast_catalog`·영상 조회본 유지 |

> **왜 `broadcast_catalog` 조회본을 두나요?**
> DB가 `enshora_user`와 `enshora_live`로 나뉘면 `user` 서비스에서 `live` DB를 직접 `JOIN`할 수 없습니다. 대신 `enshora.live.broadcast.v1`을 구독해 자기 DB 안의 `broadcast_catalog`에 방송 제목·`route_key`·상태를 복사해 두고 로컬에서 조회합니다.

---

## 4. 코드 작성·수정 시 꼭 챙길 주의사항

1. **기존 MongoDB 컨슈머([pipeline/mongodb/consumer.py](../../pipeline/mongodb/consumer.py)) 보강 필요**
   - 현재 코드는 `op in ("c", "u")`만 허용하고, 기본 토픽이 `product-events`입니다.
   - Debezium을 붙이면 초기 적재 시 **`op="r"`(스냅샷)**, 삭제 시 **`op="d"`**, 컴팩션 삭제 시 **`value=None`(tombstone)**이 들어옵니다.
   - 따라서 Debezium 연동 전 `r`은 upsert, `d`/`None`은 `delete_one({"_id": product_id})`로 처리하도록 보강하고, 환경변수를 `KAFKA_PRODUCT_TOPIC=enshora.catalog.product.v1`로 맞춥니다.
2. **결제·주문 금액 검증은 절대 조회본에 의존하지 않기**
   - `order_items`의 `product_name_snapshot`, `list_price_snapshot`, `discount_rate_snapshot`은 **주문 시점의 확정 스냅샷**으로 그대로 저장해야 합니다.
   - 이 덕분에 Kafka `order-item.v1`은 **두꺼운 메시지(Fat)**를 계속 유지해도 나중에 상품 가격이 바뀌었을 때 과거 매출이 틀어지지 않습니다.
3. **두꺼운(Fat) → 얇은(Thin) 전환 시 주의**
   - `enshora.catalog.product.v1`에 갑자기 `{"id": 1001}`만 보내면 MongoDB `replace_one`이 상품 이름·가격을 다 지워버립니다.
   - Thin 알림이 필요해지면 기존 토픽을 건드리지 말고 별도 알림 토픽(`enshora.catalog.product-notification.v1`)을 추가합니다.
4. **오프셋 커밋 원칙 (`AGENTS.md`)**
   - MongoDB·ES·로컬 조회본 저장이 **성공한 것을 확인한 뒤** 오프셋을 동기 커밋합니다(`enable.auto.commit=False`).
