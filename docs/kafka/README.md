# Enshora Kafka 토픽·키·파티션·컨슈머 그룹 가이드

> **이 문서의 목적**: 4개 MSA 서비스(`user`·`live`·`video`·`admin`)와 데이터 파이프라인 간 **Kafka 토픽·키·파티션·컨슈머 그룹 계약**을 고정해 팀원 모두가 같은 기준으로 개발·운영하기 위한 안내서입니다.

- **브로커 주소**: `.180:9092` (`kafka-01`, Kafka 4.4.0 KRaft 단일 노드, `RF=1`)
- **모니터링 · 웹 UI**: 상시 관제(컨슈머 Lag · 토픽 유입량 · 커넥터 상태)는 공유 Grafana(`.251:3000`, `2. Data & MLOps Pipeline`) · Prometheus(`.251:9090`)로 이관했습니다. Kafbat UI(`.180:8080`)는 평소 중지(`disabled`) 상태이며, 실제 메시지 조회·토픽 관리·오프셋 리셋·커넥터 제어는 아래 [6장 명령어](#6-kafka-조회운영-명령어-kafbat-대체--온디맨드) 또는 에이전트 요청을 사용합니다.
- **토픽 생성 스크립트**: [infra/kafka/create-topics.sh](../../infra/kafka/create-topics.sh)
- **전체 아키텍처**: [docs/images/architecture.svg](../images/architecture.svg)

---

## 1. 담당 MSA 서비스별 문서 (내 담당 문서부터 보세요)

| 담당 서비스 | 담당자 | 주 역할 | 가이드 문서 |
| --- | --- | --- | --- |
| **회원·상품·주문 (`user:8000`)** | 전희정 | 상품·주문 CDC 발행, 방송 로컬 조회본(`broadcast_catalog`)·MongoDB·ES 연동 | [user.md](user.md) |
| **실시간 라이브 (`live:8000`)** | 이세훈 | 방송·채팅·좋아요·시청자 발행, 핫 파티션 방지, 상품 조회본 구독 | [live.md](live.md) |
| **다시보기·쇼츠 (`video:8200`)** | 조경호 | MinIO 녹화 업로드 후 영상 자산 발행, 방송 조회본 구독 | [video.md](video.md) |
| **관리자·대시보드 (`admin:8100`)** | 이자연 | 상품·방송·채팅·좋아요·주문 CDC 투영으로 5초 이내 대시보드 갱신 | [admin.md](admin.md) |

---

## 2. 왜 지금 토픽을 먼저 나누나요? (단일 DB → 4개 DB 무중단 호환)

토픽 이름에 물리 DB명을 넣지 않고 **논리 도메인 이름(`enshora.<domain>.<entity>.vN`)**을 씁니다.
같은 엔티티의 v1·v2는 호환 소비자가 남아 있을 때 함께 둘 수 있습니다. DB 분리만으로 토픽 버전을 올리지는 않으며, 현재 User MSA source는 v2를 발행합니다. Admin은 상품·주문·주문품목 v2를 읽고, 기존 Live·검색 소비 경로는 필요한 v1을 유지합니다.

```text
[기존 User source]  enshora.products       ─▶ Debezium (+ SMT) ─▶ product/order v1 ─▶ 기존 소비자
[User MSA source]   enshora_user.*          ─▶ Debezium (+ SMT) ─▶ product/product-view/order/order-item v2 ─▶ 신규 소비자·Spark Gold
```

> **호환성 필수 규칙 3가지**
> 1. DB 분리 시 기존 엔티티 PK(`products.id`, `broadcasts.id`, `orders.id`)를 그대로 유지합니다.
> 2. Debezium `ByLogicalTableRouter` SMT는 기본값으로 키에 원본 DB 식별자를 덧붙이므로, DB 분리 시 키가 바뀌지 않도록 **`key.enforce.uniqueness=false`**를 반드시 지정합니다(PK 전역 보존 전제).
> 3. Debezium `message.key.columns`의 키 컬럼 구성을 동일하게 유지하고, DB 분리 시 테이블 선택자(DB명 접두사 또는 정규식 `.*\.<table>:<key_col>`)만 새 DB에 맞춥니다.

---

## 3. 전체 토픽 · 키 · 파티션 · 컨슈머 그룹 요약표 (14개 토픽 / 26파티션)

표는 저장소가 관리하는 계약이다. User v1·v2와 Live·Video CDC가 구성되어 있으며, 운영 Live 커넥터가 `RUNNING` 상태에서 `studio_sessions`를 `enshora.live.studio-session.v1`으로 발행하고 종료 세션으로 운영 Gold를 집계하는 것을 확인했다([016 REVIEW](../changes/016-spark-gold-ml-ingestion/REVIEW.md)).

| 토픽명 | 소유 서비스 | 메시지 키 | 파티션 | 정리 정책 / 보관 | 구독 컨슈머 그룹 |
| --- | :---: | --- | :---: | --- | --- |
| `enshora.catalog.product.v1` | `user` (기존) | `product_id` | 2 | `compact` (최신 유지) | `E` |
| `enshora.catalog.product.v2` | `user` | `product_id` | 2 | `compact` (최신 유지) | `M`, `E`, `A`, `L` |
| `enshora.live.broadcast.v1` | `live` | `broadcast_id` | 2 | `compact` (최신 유지) | `E`, `S`, `A`, `U`, `V` |
| `enshora.live.studio-session.v1` | `live` | `session_id` | 1 | `compact` (최신 유지) | `S` |
| `enshora.live.broadcast-product.v1` | `live` | `broadcast_id` | 1 | `delete` (7일) | `U`, `S` |
| `enshora.live.chat.v1` | `live` | `message_id` | 3 | `delete` (24시간) | `C`, `A` |
| `enshora.live.like.v1` | `live` | `broadcast_id:user_id` | 3 | `delete` (48시간) | `A`, `S` |
| `enshora.live.watch.v1` | `live` | `watch_id` | 2 | `delete` (7일) | `S` (방송별 누적 시청) |
| `enshora.live.viewer.v1` | `live` | `broadcast_id:shard_id` | 2 | `delete` (24시간) | — |
| `enshora.commerce.order.v1` | `user` (기존) | `order_id` | 2 | `delete` (7일) | — |
| `enshora.commerce.order-item.v1` | `user` (기존) | `order_id` | 1 | `delete` (7일) | — |
| `enshora.catalog.product-view.v2` | `user` | `id` | 1 | `delete` (7일) | `S` |
| `enshora.commerce.order.v2` | `user` | `order_id` | 2 | `delete` (7일) | `S`, `A` |
| `enshora.commerce.order-item.v2` | `user` | `order_id` | 1 | `delete` (7일) | `S`, `A` |
| `enshora.video.asset.v1` | `video` | `asset_id` | 2 | `compact` (최신 유지) | `E`, `S` |

### 파티션 수를 3 / 2 / 1로 나눈 이유
- 현재 `kafka-01`은 **단일 브로커(3 vCPU / 4 GB RAM, JVM Heap 1 GB)**입니다. 파티션은 나중에 줄일 수 없고, 키 순서 보장 토픽은 늘리면 키 배치가 바뀌므로 **"과하지 않으면서 컨슈머를 2~3대까지 확장할 수 있는 최소선"**으로 잡았습니다.
  - **3 파티션 (`chat`, `like`)**: 인기 방송 1개에 트래픽이 몰려도 분산 키로 3개 파티션에 나눠 담아 병렬 처리.
  - **2 파티션 (`product`, `broadcast`, `video.asset`, `viewer`, `watch`, `order`)**: 대량 크롤링·타임세일·서버 2대 확장 시 병렬 처리 여유 확보.
  - **1 파티션 (`broadcast-product`, `order-item`)**: 빈도가 낮고 순서·단순성이 우선.

### 컨슈머 그룹 규칙 (목적지별로 반드시 분리)
**MongoDB, Elasticsearch, Spark, Admin은 절대 같은 컨슈머 그룹을 쓰지 않습니다.** 같은 그룹을 쓰면 메시지를 나눠 가져가 데이터가 빠집니다.

| 약어 | 컨슈머 그룹 / Connect sink | 역할 |
| :---: | --- | --- |
| `M` | `enshora-user-products-mongodb-sink-v2` | User v2 상품의 MongoDB 상세 문서 동기화 |
| `E` | `enshora-es-search-v1` · `enshora-products-es-sink` · `enshora-user-products-es-sink-v2` | Elasticsearch 상품·방송·영상 검색 색인 |
| `S` | `enshora-spark-bronze-raw-v1` (`groupIdPrefix`) | Spark 일반 CDC Bronze → keyed Silver snapshot |
| `C` | `enshora-spark-bronze-chat-v1` (`groupIdPrefix`) | Spark 채팅 Bronze (방송별 파티션·독립 checkpoint) |
| `A` | `enshora-admin-realtime-v1-metrics-v2` · `enshora-admin-realtime-v1-lists-v2` | 관리자 실시간 대시보드 통계 (5초 이내) |
| `U` | `enshora-user-broadcast-catalog-v1` | `user` DB 로컬 방송 조회본(`broadcast_catalog`) 동기화 |
| `L` | `enshora-live-product-catalog-v2` | `live` DB 로컬 상품 조회본(`product_catalog`) 동기화 |
| `V` | `enshora-video-broadcast-catalog-v1` | `video` DB 로컬 방송 조회본(`broadcast_catalog`) 동기화 |

---

## 4. CDC에서 절대 제외할 테이블 (보안·불필요 트래픽)

- `users` (`password_hash`, 이메일 등 인증·개인정보)
- `carts`, `cart_items` (사용자 임시 장바구니 상태)
- `popular_keywords` (파생 랭킹 데이터)
- 향후 `admin` 통계 테이블 (대시보드 집계 결과를 다시 CDC로 읽으면 무한 루프 발생)

---

## 5. 두꺼운 메시지(Fat) → 얇은 메시지(Thin) 전환 원칙

1. **1단계 (지금 — 두꺼운 메시지 / Fat)**: Debezium CDC의 `after` 전체 스냅샷을 그대로 보냅니다. 컨슈머가 다른 서비스 API를 호출하지 않고 자기 저장소(MongoDB·ES·HDFS·로컬 조회본)를 바로 갱신할 수 있습니다.
2. **2단계 (MSA 성숙 후 — 선택적 얇은 메시지 / Thin)**:
   - **Fat 유지**: `chat`, `like`, `viewer`, `order`, `order-item` 같은 **사실·이력 이벤트**는 당시 가격·할인율·증감량을 나중에 API로 복원할 수 없으므로 Fat을 유지합니다.
   - **Thin 선택 도입**: `product`, `broadcast`, `video.asset`처럼 캐시 무효화·실시간 알림·민감 필드 재조회가 필요한 경우에만 별도 알림 토픽(`*.notification.v1`)이나 `.v2` 토픽으로 분리합니다.
   - **주의**: 기존 Fat 토픽에 갑자기 ID만 담은 Thin 메시지를 섞어 보내면, `replace_one`을 쓰는 컨슈머가 문서를 덮어써 데이터를 파괴합니다.

---

## 6. Kafka 조회·운영 명령어 (Kafbat 대체 · 온디맨드)

Kafbat UI의 **상시 모니터링 기능**은 공유 Grafana(`.251:3000`, `2. Data & MLOps Pipeline`)와 Prometheus(`.251:9090`)로 이관했습니다.
토픽 메시지 JSON 확인, 토픽 생성/삭제, 컨슈머 오프셋 리셋, 커넥터 재시작이 필요할 때는 **에이전트에게 요청**하거나 `kafka-01`(`.180`)에 SSH 접속해 아래 명령어를 실행합니다.

### 6.1 실제 메시지 JSON 조회 · 검색

```bash
# 처음부터 최대 10건 조회 (키·타임스탬프 포함)
/etc/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic enshora.catalog.product.v2 \
  --from-beginning --max-messages 10 \
  --property print.key=true --property print.timestamp=true

# 실시간 신규 메시지 확인 (Ctrl+C로 종료)
/etc/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic enshora.live.chat.v1 \
  --property print.key=true --property print.timestamp=true

# 특정 키워드/ID가 포함된 메시지 검색 (최대 5건)
/etc/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic enshora.catalog.product.v2 \
  --from-beginning --timeout-ms 5000 \
  --property print.key=true | grep -m 5 '"id":123'
```

### 6.2 토픽 목록 · 상세 · 생성 · 삭제

```bash
# 토픽 목록 및 파티션/보관 설정 확인
/etc/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list
/etc/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic <토픽명>

# 토픽 생성 (저장소 표준 스크립트 우선 사용: infra/kafka/create-topics.sh)
/etc/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --if-not-exists --topic <토픽명> \
  --partitions 2 --replication-factor 1

# 토픽 삭제 (운영 데이터 영구 삭제 주의)
/etc/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --delete --topic <토픽명>
```

### 6.3 컨슈머 그룹 Lag 확인 · 오프셋 리셋

```bash
# 컨슈머 그룹 목록 및 토픽별 Lag 확인
/etc/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --list
/etc/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group <그룹명>

# 오프셋 리셋 (대상 컨슈머 중지 후 --dry-run으로 먼저 확인, 실행 시 --execute로 변경)
/etc/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group <그룹명> --topic <토픽명> \
  --reset-offsets --to-latest --dry-run
# 옵션: --to-earliest | --to-latest | --to-offset <번호> | --shift-by <증감>
```

### 6.4 Debezium 커넥터 상태 조회 · 재시작

```bash
# 전체 커넥터 및 태스크 상태 요약
curl -s "http://localhost:8083/connectors?expand=status" | jq 'to_entries[] | {name: .key, connector: .value.status.connector.state, tasks: [.value.status.tasks[].state]}'

# 특정 커넥터 재시작 (태스크 포함)
curl -X POST "http://localhost:8083/connectors/<커넥터명>/restart?includeTasks=true&onlyFailed=false"
```

### 6.5 Kafbat UI 임시 기동 (온디맨드)

웹 UI 화면이 꼭 필요할 때만 잠깐 켰다가 작업 후 바로 중지합니다.

```bash
sudo systemctl start kafbat-ui   # .180:8080 접속
sudo systemctl stop kafbat-ui    # 작업 완료 후 중지
```
