# 채팅 HDFS Silver·Gold 1차 구현 검토

- `gold-batch`는 기존 Bronze를 방송별 채팅 Silver로 정리한 다음 HDFS에 일별 Gold Parquet을 저장한다. Admin 적재는 공개된 Parquet을 다시 읽고 기존 판매 집계·upsert를 사용한다.
- Kafka 토픽·커넥터, DB DDL, API, 프론트는 기존 코드 그대로다. 날짜 키는 KST 발송일이며, Gold 파티션 단위는 날짜와 방송 ID다.
- 실제 방송 2의 Bronze 데이터를 격리 HDFS `/test/enshora-chat-038.0NvYOp/`로 복사한 뒤 같은 입력에서 기존 `main`의 채팅 집계와 신규 Silver·Gold 결과를 비교했다. 2026-12-29의 채팅 61건 및 감성 필드 `NULL`이 일치했다. HDFS Gold Parquet을 다시 열어 확인했다. YARN `application_1798601648182_0016` 성공.
- 실제 진입점 `GOLD_PREVIEW=1 ./submit.sh gold-batch`로 일반 Silver와 Gold YARN 앱 `application_1798601648182_0017`·`0018`이 성공했다. 격리 경로 `/test/enshora-chat-038.ykhtMX/`에서 채팅 Silver 파일과 일별 Gold 파일을 확인했다. Gold의 `chat_count` 및 `total_chat_count`는 각각 61건이고, Admin DB 적재를 건너뛰는 미리보기로 검증했다.
- KNU 테스트 사전을 사용한 검증 데이터에서도 기존·신규 결과가 이틀에 걸쳐 총 3건으로 일치했다. 자정 경계, 중복·수정, 전화번호 마스킹, 공백, 잘못된 시각, 입력 누락과 재실행을 검증했다. 확인된 삭제로 마지막 채팅이 사라진 날짜는 기존 코드가 행을 생략하지만 신규 코드는 0을 저장한다.
- 회귀 테스트 `pipeline/spark/tests/test_chat_medallion.py`를 Spark 4.1.4로 실행했다. Ruff 검사·포맷, Python 컴파일, 변경된 셸 두 파일의 `bash -n`, `git diff --check`가 통과했다.
- 1분 Gold는 2차 범위다. 기존 운영의 원문 자동 정리 보류 정책을 유지했고 채팅 Silver에 제한 권한을 적용했다. 운영 배치 배포와 운영 DB 적재는 수행하지 않았다.
