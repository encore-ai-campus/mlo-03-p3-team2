# 관리자 Kafka 실시간 대시보드

- 서비스: `admin:8100` / 관리자 집계 DB: `enshora_admin`
- 컨슈머 그룹: `enshora-admin-realtime-v1`
- 관리자 집계 테이블은 Debezium CDC 대상에서 제외합니다.
- 코드와 배포 설정은 이 변경 브랜치에 구현했습니다. 운영 반영은 Jenkins 배포와 실제 메시지 검증이 끝난 뒤 완료로 기록합니다.

## 구독 토픽과 지표

| 토픽 | 관리자 DB 투영 | 대시보드 지표 |
| --- | --- | --- |
| `enshora.catalog.product.v1` | 상품 ID별 최신 활성 상태 | 상품 수 |
| `enshora.live.broadcast.v1` | 방송 ID별 최신 유형·삭제 상태 | 라이브 방송 수 |
| `enshora.live.chat.v1` | 메시지 ID별 활성 상태 | 채팅 수 |
| `enshora.live.like.v1` | `(broadcast_id, user_id)`별 최신 `tap_count` | 좋아요 수 |
| `enshora.commerce.order.v1` | 주문 ID별 최신 상태·주문 금액 | 전체 주문, 결제 완료 주문·금액 |
| `enshora.commerce.order-item.v1` | 품목 ID별 최신 주문·방송 연결 | 후속 방송별 집계용 상태 |

시청자 수 토픽은 현재 관리자 API 지표 계약에 포함하지 않아 이 worker가 구독하지 않습니다.
현재 `paid_order_amount`는 `orders.status = 'paid'`인 주문의 `total_amount` 합계입니다. 주문 품목 금액을 별도로 더하지 않아 주문 총액이 중복 합산되지 않습니다.

## 중복 방지와 처리 순서

1. 원본 DB 스냅샷을 관리자 DB의 `admin_realtime_*` 테이블에 한 번 적재합니다.
2. `admin_realtime_offsets`에는 토픽·파티션별 마지막 처리 offset만 저장합니다. 같은 offset이 재전달되면 집계하지 않습니다.
3. offset 진행과 엔티티 상태·지표 갱신은 같은 DB 트랜잭션에서 커밋합니다.
4. DB 커밋이 끝난 뒤 Kafka offset을 동기 커밋합니다. DB 커밋 후 Kafka 커밋이 실패해 재전달되어도 관리자 DB checkpoint가 중복 적용을 막습니다.
5. offset이 새 값이어도 같은 엔티티 상태는 다시 더하지 않습니다. like는 누적 `tap_count`와 기존 값을 비교하고, 주문은 결제 상태·금액의 차이만 반영합니다.

처리 지연은 Debezium의 `ts_ms`를 우선 쓰고, 값이 없을 때 Kafka record timestamp를 사용합니다.

이 순서는 Kafka 전달의 at-least-once 특성을 전제로 합니다. partition의 메시지는 순서대로 처리하고, `updated_at`이 더 오래된 상태는 무시합니다. 같은 timestamp인 새 상태는 처리해 빠른 연속 변경을 놓치지 않습니다.

## 최초 초기화와 배포

1. 운영 변경 승인 후 관리자 DB 접속 대상과 백업을 확인합니다. 기존 계정 테이블이 있는 `enshora_admin`에서 [집계 DDL](../../backend/admin/sql/002_admin_realtime.sql)을 실행합니다. 9개 테이블 생성을 확인하고 일부만 생성됐다면 기존 구조를 대조한 뒤 재개합니다.
2. 양쪽 worker가 중지된 최초 구축 시점에 한 곳에서만 적재합니다. 아래 경로는 새 코드와 의존성을 준비한 릴리스로 바꿉니다. `admin/.env`의 관리자 DB와 원본 DB가 각각 `enshora_admin`, `enshora`인지 확인합니다.

```bash
cd /srv/fastapi-admin/releases/deploy.XXXXXXXX
sudo -u enshora-admin .venv/bin/python -m admin.realtime.bootstrap
```

3. 관리자 DB에서 `SELECT initialized_at FROM admin_realtime_bootstrap WHERE id = 1;`의 완료 시각과 `admin_realtime_metrics`의 집계값을 확인합니다. 적재 실패 시 완료 시각을 직접 채우지 말고 원인을 해결한 뒤 재실행합니다. 기존 계정과 원본 테이블은 변경하지 않습니다.

## 일반 배포

현재 main 커밋에 admin 배포 태그가 있어야 합니다. Jenkins는 초기화 상태만 조회합니다. 검사 실패 시 기존 슬롯을 유지하고, 대상 API의 헬스 응답과 색상, 인증 검사 및 worker 상태가 정상일 때 전환합니다.

배포 후 각 FastAPI 서버에서 확인합니다.

```bash
systemctl status enshora-admin-realtime.service --no-pager
systemctl show -p ActiveState -p ExecStart enshora-admin-realtime.service
```

Kafbat에서 `enshora-admin-realtime-v1` 그룹과 각 토픽의 lag가 줄어드는지 확인합니다. 서비스가 active인 것만으로 Kafka 연결·소비를 증명하지는 않으므로, 관리자 대시보드의 최근 처리 지연과 group offset도 함께 확인합니다.

## 5초 및 중복 집계 검증

- 화면은 2초마다 `/api/admin/dashboard`를 다시 조회합니다.
- 운영 검증은 실제 채팅 1건과 실제 좋아요 변경 후 대시보드 수치가 5초 안에 바뀌는지 시간을 기록합니다.
- 매출은 승인된 테스트 환경에서 결제 완료 주문 이벤트가 발생한 뒤 `paid_order_count`와 `paid_order_amount`를 확인합니다. 주문 토픽에 실제 메시지가 없으면 매출 E2E는 미검증으로 둡니다.
- 재전달 방지는 로컬 테스트에서 같은 offset, 새 offset의 동일 엔티티 상태, like c/u/r/d, 주문 상태 변경을 확인합니다. 운영에서는 worker 재시작 뒤 같은 수치가 유지되는지 확인합니다.
- 5초 측정은 마지막 Kafka 이벤트의 처리 지연과 화면 갱신 시간을 같이 기록합니다. 테스트 이벤트를 운영 주문 DB에 임의 삽입하지 않습니다.

## 장애 확인

- 대시보드가 `REALTIME_PROJECTION_NOT_READY`를 반환하면 최초 적재 완료 시각과 관리자 DB 연결 대상을 확인합니다.
- worker가 내려가 있으면 `systemctl status`와 `journalctl -u enshora-admin-realtime.service -n 100 --no-pager`에서 DB 연결, 초기화 상태, broker 오류를 확인합니다.
- consumer group이 없거나 lag가 계속 늘면 `ADMIN_KAFKA_BOOTSTRAP_SERVERS`, 구독 토픽 이름, Debezium connector 상태를 확인합니다.
- worker와 group이 정상인데 지표가 안 바뀌면 원본 변경이 해당 CDC 토픽에 발행됐는지 먼저 확인합니다. 대시보드 집계는 원본 DB를 직접 폴링하지 않습니다.

## 호환성과 롤백

- 스키마 변경은 관리자 DB에 신규 `admin_realtime_*` 테이블만 추가합니다. 기존 관리자 계정과 원본 서비스 테이블은 수정하지 않습니다.
- 문제가 있으면 HAProxy를 기존 관리자 API 슬롯으로 되돌리고, 해당 슬롯의 worker를 중지합니다. 대시보드 API와 frontend는 같은 버전으로 함께 롤백합니다.
- 집계 테이블과 partition checkpoint는 롤백 중에도 삭제하지 않습니다. 원본 DB에 계속 남아 있어 다시 배포할 때 기준선을 재생성할 수 있습니다.
