# 채팅·감성·주문 통합 HDFS Gold 검증

- `gold-batch`는 채팅과 주문 집계일의 합집합으로 통합 Parquet을 만든다. 스키마·키·저장 건수를 확인한 실행 경로를 공개하고, 다시 읽은 행을 적재 모드별로 MariaDB에 반영한다.
- 격리 YARN `application_1798601648182_0045`에서 통합 Gold 회귀 검증을 통과했다. 채팅과 주문이 같은 날, 채팅 전용일, 주문 전용일, 확인된 0건, 미수집·감성 미실행, 중복 키, HDFS 공개 실패 시 JDBC 미호출을 확인했다.
- Spark 로컬 모드에서 기존 `test_chat_medallion.py` 및 `check_gold.py`를 통과했다. 채팅 삭제·수정·KST 자정 경계, 주문·결제·환불·취소 집계와 기존 upsert SQL을 확인했다.
- 실제 방송 4411의 원본으로 `GOLD_PREVIEW=1 ./submit.sh gold-batch`를 실행했다. 격리 YARN Silver `application_1798601648182_0048`과 Gold `application_1798601648182_0049`가 성공했고, `/test/enshora-gold-043.l3ioFx/preview/analytics` 아래에 2026-12-30 통합 Parquet을 확인했다.
- 격리 HDFS `/test/enshora-gold-043.l3ioFx/jdbc`와 임시 MariaDB 10.11.14에서 실제 JDBC 적재를 검증했다. 일부 모드의 커밋 후 제약 조건으로 적재를 실패시켰고, 동일 공개본으로 재시도해 3행, 동일 집계 시각, 채팅·감성 값 보존, 중복 없음과 완료 마커를 확인했다.
- 변경 Python 파일 Ruff·컴파일, 변경 셸 2개 `bash -n`, `git diff --check`를 통과했다.
- 운영 배포 및 운영 DB 쓰기는 수행하지 않았다. 배포 시 gw-01의 통합 Gold 경로 쓰기 권한과 첫 정기 배치의 HDFS 공개본·DB 표본을 확인한다. 원복은 계획서의 절차를 따른다.

## 최신 main 반영 후 재검증

- #290의 종료일 좋아요 집계를 통합 Parquet과 재적재에 포함했다. 격리 MariaDB 10.11.14에서 미수집 좋아요는 기존 9건을 유지하고, 확인된 0건은 기존 11건을 0건으로 갱신하는 것을 확인했다. 재적재 후 3행과 집계 시각도 유지됐다.
- 최신 `main` `c6a5ccc` 기준으로 통합 회귀 YARN 앱 `application_1798601648182_0050`, 로컬 채팅·주문·좋아요 회귀 검증을 통과했다. 실제 방송 4411의 미리보기 YARN 앱 `application_1798601648182_0051`·`0052`에서 좋아요 열을 포함한 통합 Parquet을 격리 HDFS에 다시 공개했다.

## 운영 배포 검증 (2026-12-30)

- gw-01의 직전 파일 3개를 `/home/hadoop/enshora-timers-01/.backup-pr293-20261230T120542Z`에 백업하고 #293을 반영했다. 기존 채팅 정리 명령을 유지했다. 기존 Gold DB 접속 항목만 운영 서비스 환경 파일에 연결하고 스키마와 권한은 변경하지 않았다.
- 운영 Bronze 두 앱이 실행 중인 상태에서 Silver `application_1798630084154_0004`와 Gold `application_1798630084154_0005`가 성공했다. `/gold/enshora/analytics-daily/20261230T120801490177Z-f44941863d184d0eb85bfcfebdf5f8b3`의 Parquet, `_DB_COMMITTED`, MariaDB 4행의 키·집계 시각·적재 대상 지표를 대조했다.
- 2026-12-30 방송 키 `115`는 `sales_only`였다. 채팅은 HDFS와 DB 모두 `NULL`이었고 결제 1,459,800원·8건, 환불 236,700원·2건, 취소 0건이 일치했다. 나머지 3행은 감성 모델 미실행 모드로 적재됐다.
- 격리 MariaDB에서 JDBC upsert에 결과 테이블의 `SELECT`·`INSERT`·`UPDATE`가 필요함을 확인했다. 채팅 없는 주문 입력으로 MariaDB 호출 직전 공개 Parquet을 읽고 적재 완료 마커와 DB 행을 검증했다.
- 미래 시각이 기록돼 있던 Gold 타이머 상태를 백업하고 운영 배치 완료 시각으로 바로잡았다. 2026-12-30 검증 당시 Gold 타이머의 다음 실행 예정 시각은 21:30 KST였다. 같은 시점에 Bronze 타이머에는 별도의 미래 시각 기록이 남아 있었고, Bronze 앱 두 개가 실행 중이었다.
