# 관리자 데이터 처리 화면 — Kafka 밀림·HDFS 블록 점검 — PLAN

- 위험도: R2 | 담당: 이자연 | 상태: 구현 완료·배포 전 ([REVIEW](REVIEW.md)) | 공유: 조경호(HDFS 손상 블록)
- 목적: Grafana를 열지 않아도 데이터가 밀리거나 HDFS 블록이 손상됐는지 `데이터 처리` 화면에서 알 수 있게 한다.

## 1. 계약
- `GET /api/admin/pipeline/overview` 응답에 추가한다. 기존 필드는 바꾸지 않는다.
  - `lags[]`: `key`, `label`, `status`(`ok`·`delayed`·`unavailable`), `messages`(현재 밀린 메시지 수, 조회 실패는 `null`)
  - `hdfs`: `status`(`ok`·`warning`·`danger`·`unavailable`), `missing_blocks`, `corrupt_blocks`, `under_replicated_blocks`, `dead_nodes`
- 값은 기존 `ADMIN_PROMETHEUS_URL`로 읽는다. 새 환경변수는 없다.

## 2. 판정 기준
- 밀림: 최근 5분 동안 한 번도 0이 되지 않으면 `지연`. 잠깐 쌓였다 처리되는 경우는 정상으로 본다. 음수는 0으로 본다.
- HDFS: 누락 블록이 있으면 `위험`, 손상·복제 부족 블록이나 중단된 노드가 있으면 `주의`.
- 대상 그룹: 관리자 실시간 통계, 관리자 목록, 상품 검색(ES), 상품 상세(MongoDB), 라이브 상품 목록, 영상 방송 목록. 교체된 v1 그룹은 제외한다.
- Spark 원본 저장은 컨슈머 그룹에 위치를 남기지 않아 밀림 대상이 아니다. 기존 `원본 저장` 상태로 확인한다.

## 3. 변경 파일
- `backend/admin/analytics/overview.py`, `backend/admin/tests/test_admin_overview.py`
- `frontend/src/features/admin/components/PipelineHealth.vue`(신규), `AdminPipelinePanel.vue`
- 실행 중인 원본 저장 작업이 없을 때 `조회 실패`로 나오던 기존 오류를 `실패`로 바로잡는다.

## 4. 인수 조건
- [x] 일부 그룹 값이 없으면 그 그룹만 `조회 실패`이고 나머지는 보인다.
- [x] 화면 값이 Prometheus 값과 같고, 내부 주소는 응답에 나오지 않는다.
- [x] 백엔드·프론트 필수 검증 통과, PC·모바일 화면 확인
- 롤백: PR을 되돌린다. DB 변경은 없다.
