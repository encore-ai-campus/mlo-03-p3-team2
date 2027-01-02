# 관리자 Kafka 실시간 대시보드

- 서비스: `admin:8100` / 관리자 집계 DB: `enshora_admin`
- 대시보드 집계 그룹: enshora-admin-realtime-v1-metrics-v2
- Admin 목록 그룹: enshora-admin-realtime-v1-lists-v2
- 관리자 집계 테이블은 Debezium CDC 대상에서 제외합니다.
- 코드와 배포 설정은 이 변경 브랜치에 구현했습니다. 운영 반영은 Jenkins 배포와 실제 메시지 검증이 끝난 뒤 완료로 기록합니다.

## 구독 토픽과 지표

| 토픽 | 관리자 DB 투영 | 대시보드 지표 |
| --- | --- | --- |
| `enshora.catalog.product.v2` | `enshora_user.products`의 최신 활성 상태 | 상품 수 |
| `enshora.live.broadcast.v1` | 방송 ID별 최신 유형·삭제 상태 | 라이브 방송 수 |
| `enshora.live.chat.v1` | 메시지 ID별 활성 상태 | 채팅 수 |
| `enshora.live.like.v1` | `(broadcast_id, user_id)`별 최신 `tap_count` | 좋아요 수 |
| `enshora.commerce.order.v2` | `enshora_user.orders`의 최신 상태·주문 금액 | 전체 주문, 결제 주문 수·결제금액 |
| `enshora.commerce.order-item.v2` | `enshora_user.order_items`의 최신 주문·방송 연결 | 후속 방송별 집계용 상태 |

시청자 수 토픽은 현재 관리자 API 지표 계약에 포함하지 않아 이 worker가 구독하지 않습니다. Live는 1초 동안 시청자 연결 변화를 모아 현재 인원을 전송하고, 송출 중인 세션의 최대 동시 시청자 수(`peak_viewer_connections`)가 커질 때만 저장합니다. 읽기 전용 서버에서는 기록을 건너뜁니다.
결제 주문 수(`paid_order_count`)는 `paid`·`refunded` 상태의 주문 수입니다. 결제금액(`paid_order_amount`)은 `paid` 상태 주문의 `total_amount` 합계입니다. 방송별 결제 주문 수는 방송마다 주문을 한 번씩 세며, 결제금액(`sales_amount`)과 결제 상품 수(`sold_quantity`)에는 `paid` 주문의 품목만 포함합니다.
상품·주문·주문품목은 User v2 전용 projection에 저장해 기존 v1 집계와 ID가 충돌하지 않게 합니다. `admin_realtime_v2_ready` 행을 기록하기 전까지 대시보드는 보존된 기존 수치를 표시합니다.

## Admin 목록 조회 토픽

| 토픽 | 원본 | Admin 목록 |
| --- | --- | --- |
| enshora.catalog.product.v2 | enshora_user.products | 상품 |
| enshora.commerce.order.v2 | enshora_user.orders | 주문 |
| enshora.live.broadcast.v1 | enshora_live.broadcasts | 방송 |

상품·주문 v2는 User 전용 CDC이며 목록과 상단 집계가 모두 이 토픽을 읽습니다. 방송·채팅·좋아요 지표는 Live v1 토픽을 유지합니다.

Spark Gold도 주문·주문품목 v2를 별도 컨슈머 그룹으로 읽습니다.

## 중복 방지와 처리 순서

1. 기존 집계와 체크포인트를 보존합니다. 신규 구축은 아래 절차에 따라 Kafka 스냅샷부터 재생합니다.
2. `admin_realtime_offsets`에는 토픽·파티션별 마지막 처리 offset만 저장합니다. 같은 offset이 재전달되면 집계하지 않습니다.
3. offset 진행과 엔티티 상태·지표 갱신은 같은 DB 트랜잭션에서 커밋합니다.
4. DB 커밋이 끝난 뒤 Kafka offset을 동기 커밋합니다. DB 커밋 후 Kafka 커밋이 실패해 재전달되어도 관리자 DB checkpoint가 중복 적용을 막습니다.
5. offset이 새 값이어도 같은 엔티티 상태는 다시 더하지 않습니다. like는 `tap_count`와 기존 값을 비교해 차이만 반영하고 취소(삭제)되면 기존 값을 빼며, 주문은 결제 상태·금액의 차이만 반영합니다.

처리 지연은 Debezium의 `ts_ms`를 우선 쓰고, 값이 없을 때 Kafka record timestamp를 사용합니다.

이 순서는 Kafka 전달의 at-least-once 특성을 전제로 합니다. partition의 메시지는 순서대로 처리하고, `updated_at`이 더 오래된 상태는 무시합니다. 같은 timestamp인 새 상태는 처리해 빠른 연속 변경을 놓치지 않습니다.

## 초기 적재와 DB 분리 전환

1. 기존 Admin 집계 기준선과 계정이 준비돼 있는지 확인합니다. enshora_user의 상품·주문·주문상품 v2 토픽을 원본이 비어 있을 때 no_data로 시작했는지 확인합니다.
2. 초기 목록 그룹은 enshora-admin-realtime-v1-lists-v2입니다. 상품 v2는 compact 토픽이라 현재 키별 상태를 재현합니다. 주문 v2는 7일 보존이므로 최초 적재 시 각 파티션의 low watermark가 0이어야 합니다. 이 조건이 아니면 전체 주문을 재현했다고 표시하지 않습니다.
3. Jenkins Admin 배포는 목록 DDL과 `005_admin_realtime_v2.sql`을 멱등 적용하고 집계·목록 worker를 시작합니다. 집계 worker는 User v2 상품·주문·주문품목과 Live v1 방송·채팅·좋아요를 읽습니다.
4. 모든 집계 토픽의 Kafka high watermark까지 `admin_realtime_offsets`가 따라온 뒤 `admin_realtime_v2_ready`를 기록합니다. 최초 재생에서 주문·주문품목 low watermark가 0이 아니거나 시간이 초과되면 기존 HAProxy 슬롯을 유지합니다.
5. 목록 토픽도 high watermark까지 재생된 뒤 ready 처리합니다. 전환 뒤 상품·주문 목록과 상단 집계를 실제 User 원본 및 v2 Kafka 이벤트와 대조합니다.

## 일반 배포

현재 main 커밋에 admin 배포 태그가 있어야 합니다. Jenkins는 기존 집계 기준선을 확인하고 목록 DDL, Kafka 재생, ready 상태를 준비합니다. 검사 실패 시 기존 슬롯을 유지하고, 대상 API의 헬스 응답과 색상 및 인증 검사가 정상일 때 전환합니다.

배포 후 각 FastAPI 서버에서 확인합니다.

```bash
systemctl status enshora-admin-realtime.service enshora-admin-lists.service --no-pager
systemctl show -p ActiveState -p ExecStart enshora-admin-realtime.service
```

공유 Grafana(`.251:3000`, `2. Data & MLOps Pipeline`) 또는 `kafka-01`의 `kafka-consumer-groups.sh`([명령어 안내](README.md#6-kafka-조회운영-명령어-kafbat-대체--온디맨드))로 `enshora-admin-realtime-v1-metrics-v2`와 `enshora-admin-realtime-v1-lists-v2` 그룹의 각 토픽 lag가 줄어드는지 확인합니다. 서비스가 active인 것만으로 Kafka 연결·소비를 증명하지는 않으므로, 관리자 대시보드의 최근 처리 지연과 group offset도 함께 확인합니다.

## 5초 및 중복 집계 검증

- 화면은 2초마다 `/api/admin/dashboard`를 다시 조회합니다.
- 운영 검증은 실제 채팅 1건과 실제 좋아요 변경 후 대시보드 수치가 5초 안에 바뀌는지 시간을 기록합니다.
- 승인된 테스트 환경에서 결제·환불 이벤트를 발생시켜 결제 주문 수(`paid_order_count`)는 유지되고 결제금액(`paid_order_amount`)은 줄어드는지 확인합니다. 주문 토픽에 실제 메시지가 없으면 결제 지표 E2E는 미검증으로 둡니다.
- 재전달 방지는 로컬 테스트에서 같은 offset, 새 offset의 동일 엔티티 상태, like c/u/r/d, 주문 상태 변경을 확인합니다. 운영에서는 worker 재시작 뒤 같은 수치가 유지되는지 확인합니다.
- 5초 측정은 마지막 Kafka 이벤트의 처리 지연과 화면 갱신 시간을 같이 기록합니다. 테스트 이벤트를 운영 주문 DB에 임의 삽입하지 않습니다.

## 장애 확인

- 대시보드가 `REALTIME_PROJECTION_NOT_READY`를 반환하면 최초 적재 완료 시각과 관리자 DB 연결 대상을 확인합니다.
- worker가 내려가 있으면 `systemctl status`와 `journalctl -u enshora-admin-realtime.service -n 100 --no-pager`에서 DB 연결, 초기화 상태, broker 오류를 확인합니다.
- consumer group이 없거나 lag가 계속 늘면 `ADMIN_KAFKA_BOOTSTRAP_SERVERS`, 구독 토픽 이름, Debezium connector 상태를 확인합니다.
- worker와 group이 정상인데 지표가 안 바뀌면 원본 변경이 해당 CDC 토픽에 발행됐는지 먼저 확인합니다. 대시보드 집계는 원본 DB를 직접 폴링하지 않습니다.

## 호환성과 롤백

- 목록·User v2 집계 스키마는 관리자 DB에 신규 projection 테이블만 추가합니다. 기존 관리자 계정, 집계 projection, 원본 서비스 테이블은 수정·삭제하지 않습니다.
- 문제가 있으면 HAProxy를 이전 관리자 API 슬롯으로 되돌립니다. 이전 worker는 보존된 v1 projection과 metrics를 사용하고, 새 v2 테이블은 삭제하지 않습니다.
- 집계 테이블과 partition checkpoint는 롤백 중에도 유지합니다. 재배포 시 v2 ready 상태와 consumer lag를 다시 확인합니다.
