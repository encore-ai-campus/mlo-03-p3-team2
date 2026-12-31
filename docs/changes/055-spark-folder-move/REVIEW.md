# Spark 코드 단계별 폴더 이동 — REVIEW

- 관련 PLAN: [PLAN.md](PLAN.md)

## 1. 검증 결과
- AC-01 완료: Python 파일은 내용 변경 없이 위치만 옮겼다(Git 이름 변경 100%).
- AC-02 완료: 가짜 `spark-submit`·`yarn`으로 `bronze`, `gold-preview`, `gold-production`을 실행해 제출 옵션, 앱 코드, 묶음 파일이 이동 전과 같음을 확인했다.
- `ruff check`·`ruff format --check`, Python 컴파일, 셸 2개 `bash -n` 통과
- 미실행: 로컬에 Spark와 Java가 없어 `validation/` 검증과 실제 YARN 제출은 실행하지 않았다.

## 2. 리뷰 · 보완 내역
- 검증 코드가 다른 폴더의 코드를 불러오게 되어 `PYTHONPATH` 실행 방법을 `pipeline/spark/README.md`에 추가했다.
- PR #309와 임시로 병합했을 때 `pipeline/`에서는 충돌이 없었다.

## 3. 남은 과제 · 공유 사항
- `gold_batch.py`를 `silver/chat_silver.py`, `common/hdfs.py`, `gold/gold_batch.py`로 나누기
- `gw-01` 서버 반영(PLAN 4장). 그 전까지 서버는 이전 배치로 계속 실행된다.
