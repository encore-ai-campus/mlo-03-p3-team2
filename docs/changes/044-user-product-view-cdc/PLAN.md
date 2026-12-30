# User 상품 조회 CDC 운영 연결 — PLAN

- 위험도: R3 | 담당: 전희정 | 공유: 조경호(인프라), 파이프라인·관리자 집계 담당
- 상태: 작업자 승인 · 운영 적용 완료 ([REVIEW.md](REVIEW.md))
- 목적: User `product_views` INSERT를 `enshora.catalog.product-view.v2`로 발행하고 조회 이력 수집 가능 여부를 검증한다.

## 1. 현재 상태
- 운영 `enshora-user-mariadb-source` connector/task는 RUNNING이다.
- 운영 `table.include.list`는 products/orders/order_items만 포함한다. 저장소 예시 설정에는 product_views 변환이 있으나 운영에는 반영되지 않았다.
- `enshora.catalog.product-view.v2` 토픽은 현재 없다.
- User API는 UUID `view_id`를 받고, DB unique key와 멱등 INSERT로 재전송을 한 건으로 제한한다. 같은 UUID를 다른 상품/방송에 쓰면 409다.
- 운영 connector는 `snapshot.mode=no_data`이므로 등록만으로 기존 행은 발행되지 않는다.

## 2. 변경 및 계약
- 운영 connector에 `enshora_user.product_views` 캡처와 `enshora.catalog.product-view.v2` 라우팅을 추가한다.
- 토픽은 기존 이력형 CDC와 동일하게 `cleanup.policy=delete`, 보존 7일, 파티션 1개, replication factor 1로 생성한다. `view_id`는 원본 row의 UUID이며 재전송 중복은 DB에서 제거한다.
- `infra/kafka/create-topics.sh`와 User connector 예시를 함께 갱신해 다음 운영 재구성에도 설정이 유지되게 한다.
- 새 API 조회 1건을 기록한 뒤 해당 `view_id`와 대응하는 CDC 이벤트 1건을 토픽에서 확인한다. 같은 요청 재전송은 DB 행과 CDC 신규 이벤트가 늘지 않는지 확인한다.

## 3. 기존 기록 백필
- 기존 `product_views`는 `snapshot.mode=no_data` 설정에서 자동 백필되지 않는다.
- 전체 connector snapshot 전환은 상품·주문 등 다른 테이블의 재발행 영향이 있어 사용하지 않는다.
- 이번 범위에는 백필을 실행하지 않는다. 먼저 조회 수 집계 소비 경로(Spark Bronze/Gold 또는 별도 집계 consumer)를 구현하고, 그 경로가 `view_id` 기준 중복 제거 및 조회일·방송 기준을 지원할 때만 기존 `product_views`를 읽기 전용으로 추출해 동일 이벤트 계약으로 별도 일회성 replay한다.
- replay는 안정적인 키를 `view_id`로 두고, 기간/건수 대조 및 동시 INSERT 경계(시작 watermark 이후 신규 CDC만 실시간 처리)를 정한 뒤 별도 계획으로 수행한다.

## 4. 적용·검증·복구
1. 승인 후 토픽을 생성하고 설정 검증 endpoint를 확인한다.
2. Connect 설정을 반영하고 connector/task RUNNING, 설정의 include list·router를 조회한다.
3. 운영 User API에 조회 1건을 기록하고 Kafka 토픽에서 `view_id`, product_id, broadcast_id, created_at을 확인한다. 같은 `view_id` 재전송은 API 멱등성과 신규 CDC 미발행을 확인한다.
4. 실패 시 connector config를 사전 조회본으로 복구하고 connector/task 상태 및 기존 캡처 테이블 발행을 확인한다. 신규 토픽은 데이터 보존을 위해 삭제하지 않는다.
- 데이터 호환성: 기존 source topic/테이블 라우팅은 변경하지 않고 새 테이블과 토픽만 추가한다.
- 시험 조회 행은 운영 User API 요청으로 추가한다.
