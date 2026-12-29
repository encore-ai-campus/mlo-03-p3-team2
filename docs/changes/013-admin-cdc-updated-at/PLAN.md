# Admin CDC `updated_at` 변환 — PLAN

- 위험도: R3 (Kafka 실시간 소비자와 Admin worker 재기동)
- 담당: 관리자 백엔드·프론트엔드 (이자연)
- 상태: 로컬 검증 완료 · 운영 반영 확인 중

## 1. 문제와 목표
- Admin worker가 Debezium `DATETIME(6)` 숫자형 `updated_at`을 `DATETIME(6)` 컬럼에 직접 바인딩하면 MariaDB 오류 1292로 종료될 수 있다.
- 현재 `origin/main` worker에는 변환이 없고, 작업 브랜치의 기존 구현에는 정수형 MicroTimestamp 변환이 있다. 실행 중인 배포 버전과 Kafka 실제 값부터 대조한다.
- worker가 `before`와 `after`의 timestamp를 DB에 넣기 전 ISO DATETIME 값으로 정규화하고, 실패 offset부터 소비를 재개한다.

## 2. 계약 및 인수 조건
- 원본 User·Live 스키마, Admin DDL, topic 이름, consumer group, offset 정책은 바꾸지 않는다.
- AC-01: 숫자형 `updated_at`이 유효한 DATETIME으로 변환되고 like 생성·수정·삭제가 projection과 지표에 반영된다.
- AC-02: 재전달/worker 재시작 후 중복 집계가 없고 `1292` 오류 없이 consumer group lag가 줄어든다.
- AC-03: 사용자가 재발행한 테스트 주문 1건의 생성·수정·삭제가 Admin 조회본에 순서대로 반영된다.

## 3. 구현과 검증
- `backend/admin/realtime/worker.py`의 Debezium `MicroTimestamp` 변환을 명시적으로 유지·보완한다.
- worker 경유 숫자 timestamp 회귀 검증을 추가하고 Admin 필수 Ruff·pytest 검증을 실행한다.
- 배포 후 두 Admin worker의 systemd 상태, 처리 로그, Kafka group offset/lag를 확인한다.
- 주문 재발행 뒤 Admin 주문 목록과 consumer offset을 대조한다. 테스트 이벤트는 사용자가 재발행한다.

## 4. 호환성 및 복구
- DB 스키마 변경 없이 기존 ISO timestamp와 Debezium MicroTimestamp를 모두 수용한다.
- 오류 시 worker를 중지하고 Admin checkpoint와 Kafka group offset을 보존한다. 수정 배포 후 같은 실패 메시지부터 재처리한다.
- 확인되지 않은 배포 버전이나 event timestamp 단위가 다르면 적용·전환 전에 해당 근거를 다시 확인한다.
