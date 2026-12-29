# Admin 대시보드 User v2 집계 전환 — PLAN

## 범위

- 위험도: R3 (Kafka 소비자, 조회 모델, Admin DB DDL, Jenkins 배포 절차)
- 담당: 관리자 백엔드·파이프라인
- 상품·주문·주문품목 상단 집계를 User v2 CDC로 계산한다.
- 방송·채팅·좋아요 지표는 기존 Live v1 토픽을 유지한다.
- User v2 계약은 `product.v2`·`order.v2`·`order-item.v2`와 `enshora_user` 원본 테이블이다.
- v2 CDC 이벤트의 `source.db`와 `source.table`을 확인한다.

## 호환성·전환

- v1과 User v2는 서로 다른 DB라 숫자 ID가 충돌할 수 있다.
- v2 상품·주문·품목은 별도 projection 테이블에 저장한다.
- 기존 v1 projection, metrics와 checkpoint는 배포 중 보존한다.
- 신규 consumer group은 `-metrics-v2` 접미사를 사용한다.
- ready 전에는 기존 대시보드 수치를 그대로 반환한다.
- v2 재생 완료 뒤 상품·주문 지표만 새 projection에서 계산한다.
- 최초 ready 전 주문·주문품목 low watermark가 0인지 확인한다.
- 주문 이력이 만료되었거나 재생이 시간 초과되면 ready와 HAProxy 전환을 막는다.
- Jenkins가 새 DDL을 멱등 적용하고 worker 시작 뒤 전체 토픽 high watermark를 기다린다.

## 복구·검증

- User 원본 DB와 Kafka 메시지는 변경하지 않는다.
- 롤백은 이전 API와 v1 projection/metrics를 사용한다.
- 롤백 때 신규 v2 테이블과 checkpoint는 삭제하지 않는다.
- 동일 ID의 v1·v2 격리, create/update/delete, paid 상태, 중복 offset을 검증한다.
- ready 전후 응답과 최초 주문 이력 만료 차단을 테스트한다.
- Admin Ruff·pytest와 Jenkins 변경 셸 문법을 검사한다.
- 서버 배포와 실제 집계 전환은 별도 승인 범위로 둔다.
