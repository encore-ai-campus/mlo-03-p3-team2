# Kafka 가이드 — 관리자·대시보드 서비스 (`backend/admin/`)

- **대상 담당자**: 기획 · 프론트엔드 · 어드민 백엔드 (이자연)
- **서비스 포트 / 향후 DB**: `admin:8100` / `enshora_admin`
- **전체 요약**: [docs/kafka/README.md](README.md)

---

## 1. 한눈에 보는 내 서비스의 Kafka 역할

- **관리자 서비스는 기본적으로 "구독(소비) 중심" 서비스입니다.**
  - 다른 서비스(`user`, `live`, `video`)가 Kafka로 발행한 방송·채팅·좋아요·시청자·주문 이벤트를 받아 **관리자 대시보드 지표**를 만듭니다.
  - 관리자가 상품이나 방송을 등록·수정할 때는 해당 원본 서비스(`user`, `live`)의 API를 호출하고, 그 변경이 원본 DB → Debezium CDC로 Kafka에 흐릅니다.
- **주의 — `enshora_admin` 통계 테이블은 CDC 대상에서 제외합니다.**
  - 집계 결과를 다시 Kafka로 발행하면 무한 루프가 생깁니다.

---

## 2. 대시보드 5초 이내 신선도: 실시간 경로 vs 이력 경로

[INTENT.md](../../INTENT.md)의 핵심 목표인 **"관리자 대시보드 최대 5초 이내 지연"**을 지키기 위해 데이터 경로를 2개로 나눕니다.

```text
Kafka 도메인 토픽 ──┬──▶ [Admin 실시간 컨슈머] ──▶ admin.realtime_broadcast_stats ──▶ 대시보드 실시간 (≤ 5초)
                    │    (그룹: enshora-admin-realtime-v1)
                    │
                    └──▶ [Spark Structured Streaming] ──▶ HDFS Silver ──▶ HDFS Gold ──▶ admin.daily_*_stats (이력·정산)
                         (그룹 접두어: enshora-spark-silver-v1)
```

- **실시간 경로**: Spark → HDFS Silver → Gold를 다 거치면 5초를 넘기기 쉽습니다. 그래서 Kafka에서 바로 읽어 `realtime_broadcast_stats`를 갱신하는 가벼운 실시간 컨슈머를 둡니다.
- **이력·정산 경로**: Spark/HDFS Gold가 정제·중복 제거된 정확한 일별/방송별 통계(`daily_broadcast_stats`, `daily_product_stats`)를 만들고, 방송 종료 후 수치를 최종 대조합니다.
- **중요**: 실시간 컨슈머와 Spark가 **같은 통계 테이블의 같은 행을 동시에 수정하지 않도록** 테이블을 분리합니다.

---

## 3. 내가 구독하는 토픽과 지표 계산법

**컨슈머 그룹 ID**: `enshora-admin-realtime-v1` (Spark의 `enshora-spark-silver-v1`과 반드시 분리)

| 구독 토픽 | 대시보드 지표 | 계산 방법 |
| --- | --- | --- |
| `enshora.live.broadcast.v1` | 방송 목록·상태(라이브 중/종료) | `broadcast_id` 기준 최신 상태 upsert |
| `enshora.live.viewer.v1` | 현재 시청자 수 / 최고 동시 시청자 | 방송별·샤드별 **가장 최근 유효값만 합산** (과거 스냅샷을 누적 합산하면 안 됨) |
| `enshora.live.chat.v1` | 누적 채팅 수 / 분당 채팅 추이 | `message_id` 중복 제거 후 건수 카운트 |
| `enshora.live.like.v1` | 누적 좋아요 수 | `op="c"`면 `after.tap_count`, `op="u"`면 `after.tap_count - before.tap_count` (**증분 `tap_delta`만 합산**, `op="r"` 스냅샷은 기준선 처리) |
| `enshora.commerce.order.v1` | 주문 건수 / 결제 완료 여부 | `orders.status = 'paid'` 확정 주문 기준 |
| `enshora.commerce.order-item.v1` | 방송별 판매량 / 매출액 | `source_broadcast_id`별로 품목 금액·수량 귀속 집계 |

---

## 4. 대시보드 집계 시 꼭 피해야 할 실수 3가지

1. **주문 1건에 여러 방송 상품이 섞일 수 있습니다**
   - 예: 주문 #9001에 방송 A 상품 30,000원 + 방송 B 상품 20,000원이 함께 들어 있으면, `orders.total_amount`(50,000원)를 양쪽에 다 더하면 매출이 2배로 뻥튀기됩니다.
   - 반드시 **`order_items.source_broadcast_id`** 기준으로 각 방송에 30,000원 / 20,000원을 나눠 귀속해야 합니다.
   - 또한 `orders.status` 기본값이 `pending`이므로, 주문 생성만으로 확정 매출에 넣지 말고 `paid` 상태와 취소(`cancelled`)/환불(`refunded`) 반영 기준을 기획에서 확정해야 합니다.
2. **좋아요 `tap_count` 중복 합산 금지**
   - `broadcast_likes.tap_count`는 유저별 누적값(`1 → 2 → 3`)입니다. `after.tap_count`를 그대로 더하지 말고 **`op="c"`(신규 INSERT)는 `after.tap_count`**, **`op="u"`(UPDATE)는 `after.tap_count - before.tap_count`**만 합산하며, **`op="r"`(초기 스냅샷)은 기준선으로만 반영**합니다.
3. **같은 메시지가 2번 와도 숫자가 2번 오르지 않게(멱등성)**
   - Kafka는 최소 1회(At-least-once) 전달이 기본이므로 장애 복구 시 같은 메시지가 다시 올 수 있습니다.
   - `likes = likes + 1`처럼 단순 증가만 하지 말고, 같은 트랜잭션 안에 처리한 이벤트 키(예: `event_id` 또는 `topic:partition:offset`)를 기록해 중복 반영을 막습니다.
