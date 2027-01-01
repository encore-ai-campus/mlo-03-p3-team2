# Kafka 가이드 — 실시간 라이브 서비스 (`backend/live/`)

- **대상 담당자**: 라이브 백엔드 (이세훈)
- **서비스 포트 / 전용 DB**: `live:8000` (단독 서버 `mediamtx-01`, `.173`) / `enshora_live`
- **전체 요약**: [docs/kafka/README.md](README.md)

---

## 1. 한눈에 보는 내 서비스의 Kafka 역할

- **내가 발행(원본 DB → Debezium CDC / 런타임 지표)**:
  - 방송 상태(`broadcasts`)와 스튜디오 세션(`studio_sessions`)
  - 방송-상품 연결(`broadcast_products`)
  - 실시간 채팅(`chat_messages`), 좋아요(`broadcast_likes`), 시청 기록(`broadcast_watches`). 동시 시청자 수는 런타임 측정값이며 Kafka 발행은 계획 단계입니다.
- **내가 구독(읽기 전용 조회본)**:
  - 상품 정보 로컬 조회본(`product_catalog`) — 방송에 상품을 붙일 때 `user` DB를 직접 조인하지 않기 위해 사용

---

## 2. 내가 소유·발행하는 토픽

| 토픽명 | 원본 소스 | 메시지 키 | 파티션 | 정리 정책 | 누구에게 가나 |
| --- | --- | --- | :---: | --- | --- |
| `enshora.live.broadcast.v1` | `broadcasts` (CDC) | `broadcast_id` (`id`) | 2 | `compact` | ES, Spark, Admin, `user`, `video` |
| `enshora.live.studio-session.v1` | `studio_sessions` (CDC) | `session_id` (`id`) | 1 | `compact` | Spark |
| `enshora.live.broadcast-product.v1` | `broadcast_products` (CDC) | `broadcast_id` | 1 | `delete` (7일) | `user`, Spark |
| `enshora.live.chat.v1` | `chat_messages` (CDC) | `message_id` (`id`) | 3 | `delete` (24시간) | Spark, Admin 실시간 |
| `enshora.live.like.v1` | `broadcast_likes` (CDC) | `broadcast_id:user_id` | 3 | `delete` (48시간) | Admin 실시간, Spark |
| `enshora.live.watch.v1` | `broadcast_watches` (CDC) | `watch_id` (`id`) | 2 | `delete` (7일) | Spark Gold → 관리자 통계 `watch_count` |
| `enshora.live.viewer.v1` | **라이브 서버 직접 발행 *(계획)*** | `broadcast_id:shard_id` | 2 | `delete` (24시간) | *(미구현 — 추후 Spark/Admin 확장)* |

> **Debezium `message.key.columns` 설정 포인트**
> - `broadcasts`, `chat_messages`는 기본 PK `id`를 그대로 씁니다.
> - `studio_sessions`는 기본 PK `id`를 그대로 씁니다. Spark는 `stream_status`가 `publishing`에서 `ended`로 바뀐 이벤트만 방송 종료 신호로 사용합니다.
> - `broadcast_products`는 `broadcast_id`, `broadcast_likes`는 `broadcast_id,user_id`를 키로 지정합니다.

> `enshora.live.studio-session.v1`은 종료 배치용 계약입니다. 운영 Live 커넥터가 `RUNNING` 상태에서 `studio_sessions`를 발행하고 종료 세션으로 운영 Gold를 집계하는 것을 확인했습니다([016 REVIEW](../changes/016-spark-gold-ml-ingestion/REVIEW.md)).

---

## 3. 핫 파티션 방지 (라이브 커머스에서 가장 중요!)

인기 라이브 방송 1개에 전체 트래픽의 90%가 몰릴 때, 채팅과 좋아요 키를 `broadcast_id`로 두면 **파티션 1개만 폭주하고 나머지 2개는 놀게 됩니다.**

- **채팅 (`enshora.live.chat.v1`)**: 키를 **`message_id`**로 두어 3개 파티션에 고르게 분산합니다.
  - 시청자 화면의 실시간 채팅 순서는 `live` WebSocket 서버가 보장합니다. Kafka는 분석·대시보드 집계용입니다.
- **좋아요 (`enshora.live.like.v1`)**: 키를 **`broadcast_id:user_id`**로 두어 같은 방송 안에서도 유저별로 3개 파티션에 분산하되, 한 유저의 등록·취소 순서는 지킵니다.
- **시청 기록 (`enshora.live.watch.v1`)**: 키를 시청 기록의 `id`로 두어 인기 방송의 기록도 2개 파티션에 분산합니다.
  - 메시지 1건은 **시청 1건**입니다. `viewer.v1`은 지금 보고 있는 사람 수이므로 서로 다릅니다.
  - 5분 안 재접속과 상시 반복 라이브는 저장할 때 제외합니다. 브라우저 ID(`browser_id`)는 `column.exclude.list`로 빼고 보냅니다.
  - `watched_at`은 UTC 기준 마이크로초입니다. 소비자는 `id`로 중복을 거르고 `op="c"` 건수를 셉니다.
- **시청자 수 (`enshora.live.viewer.v1`, 계획)**:
  - 현재 Live 발행기와 구독자는 미구현 상태이며, 추후 도입 시 접속/하트비트마다 메시지를 보내지 않고 **1초 주기로 현재 접속자 수 스냅샷**을 발행하는 계약을 따릅니다.
  - 예시: `{"broadcast_id": 42, "shard_id": 0, "active_connections": 315, "measured_at": "2026-12-28T10:00:01Z"}`

---

## 4. 내가 구독하는 토픽 (MSA 분리 후)

| 토픽명 | 컨슈머 그룹 ID | 어디에 쓰나 |
| --- | --- | --- |
| `enshora.catalog.product.v2` | `enshora-live-product-catalog-v2` | `enshora_live` 내부에 `product_catalog` 로컬 조회본 유지 (방송 화면 상품 카드 표시, 방송-상품 연결 시 상품 존재 확인) |

---

## 5. 꼭 챙길 주의사항

1. **`broadcast_likes`는 계정당 한 행이며, 취소하면 행이 삭제됩니다**
   - 좋아요 등록은 `op="c"`(`tap_count = 1`), 취소는 같은 트랜잭션의 `op="u"`(`tap_count + 1`)와 `op="d"`로 발행됩니다. 좋아요 수는 남아 있는 행 수입니다.
   - `tap_count`는 이전 누적 방식의 컬럼입니다. 정리 전의 기존 행에는 2 이상이 남아 있을 수 있습니다.
   - 컨슈머는 이벤트마다 기존 상태와의 차이만 반영합니다. Debezium 메시지에 **`before` 이미지가 포함되도록(`binlog_row_image=FULL`)** MariaDB 설정을 유지합니다:
     - `op="c"` (등록, `before`는 `null`): `after.tap_count`를 더함
     - `op="u"` (취소 직전 또는 기존 누적값 정리): `after.tap_count - before.tap_count`를 반영
     - `op="d"` (취소, `after`는 `null`): `before.tap_count`를 뺌
     - `op="r"` (초기 스냅샷, `before`는 `null`): 기준선(baseline)으로만 반영하고 실시간 증분으로 중복 합산하지 않음
2. **스트림 키·인증 토큰은 절대 Kafka에 넣지 않기**
   - MediaMTX 송출 키, JWT, 인증 정보는 DB CDC 대상 컬럼에서 제외합니다.
3. **두꺼운(Fat) → 얇은(Thin) 전환 기준**
   - `chat`, `like`, `viewer`는 실시간·이력 이벤트이므로 **계속 Fat(필요 필드만 담은 경량 스냅샷)**으로 유지합니다.
   - `broadcast.v1`도 검색·조회본 동기화용으로 Fat을 유지하고, 추후 프론트 캐시 무효화 같은 단순 신호만 필요할 때 Thin 알림 토픽을 별도 추가합니다.
