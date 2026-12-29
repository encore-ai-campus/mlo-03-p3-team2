# Admin CDC `updated_at` 변환 — REVIEW

- 계획: [PLAN.md](PLAN.md)
- PR: 준비 중

## 구현 및 인수 조건
- Debezium `DATETIME(6)` MicroTimestamp 정수를 worker에서 ISO DATETIME으로 바꾼 뒤 Admin projection에 전달한다. `before`와 `after` 모두 변환한다.
- 좋아요 c/u/d 이벤트가 worker를 통과할 때 변환 timestamp가 저장되고, 삭제 후 지표가 원래 값으로 돌아오는 회귀 테스트를 추가했다.
- AC-01 완료: 로컬 worker 경유 테스트에서 숫자형 `updated_at`의 생성·수정·삭제 통과.
- AC-02·AC-03 운영 worker 재개와 사용자의 테스트 주문 재발행 후 확인 대기.

## 검증
- `python -m ruff format --check user admin video live` — 통과 (96 files)
- `python -m ruff check user admin video live` — 통과
- `python -m pytest user/tests -q` — 통과 (18 passed)
- `python -m pytest admin/tests -q` — 통과 (15 passed)
- FastAPI/Starlette `httpx` deprecation warning 1건은 기존 환경 경고로 남아 있다.

## 운영 확인
- 배포 후 두 Admin worker 상태와 `enshora-admin-realtime-v1` lag를 확인한다.
- 테스트 주문 재발행 후 생성·수정·삭제 이벤트의 Admin 반영을 확인한다. 사용자 재발행 전까지 AC-03은 미검증이다.
- 실패 offset, Admin checkpoint, Kafka consumer group offset은 복구 과정에서 초기화하지 않는다.
