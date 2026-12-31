# 종료 방송 Gold에 KcELECTRA 적용 — PLAN

- 위험도 R3 · 구현 및 로컬 검증 승인 · 기준 `main@c2d537f` · [이슈 #305](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/305) · [4411 벤치마크](../../evidence/benchmark/2026-12-30-chat-4411-sentiment.md)

## 1. 현재 Gold 실행 경로와 범위

- [Gold 타이머](../../../pipeline/script/enshora-gold-production.timer)는 매시 0분·30분에 [서비스](../../../pipeline/script/enshora-gold-production.service)를 호출한다. 실행 경로는 `/home/hadoop/enshora-timers-01/script/run_cycle.sh gold-production`이고 제한 시간은 25분이다. gw-01에서도 이 경로를 사용한다는 [별도 운영 반영 기록](../061-gw01-watch-rollout/REVIEW.md)이 있다.
- [run_cycle.sh](../../../pipeline/script/run_cycle.sh)는 Gold 중복 실행을 막고 Bronze 앱과 체크포인트를 확인한다. 기본 종료 유예 15분, 채팅 재처리 2일로 [submit.sh](../../../pipeline/script/submit.sh)의 `gold-batch`를 호출한다.
- YARN에서 `silver_compact.py` 후 `gold_batch.py`가 실행된다. Gold는 종료 방송의 채팅 Bronze를 `/silver/enshora/chat/broadcast_id=<id>`로 정제하고, 일별·방송별 채팅 집계를 `/gold/enshora/chat-daily`에 공개한다.
- [gold_batch.py](../../../pipeline/spark/gold_batch.py)는 채팅·주문·좋아요를 `/gold/enshora/analytics-daily`의 실행별 Parquet으로 공개한 뒤, 공개본을 다시 읽어 `enshora_admin.admin_analytics_results`에 `(metric_date, broadcast_key)` 키로 upsert한다. 경로는 저장소 기본값이다.
- 변경 범위는 종료 방송 Gold의 감성 분류다. Kafka `enshora.live.chat.v1`, Bronze 수집, Silver·Gold 스키마와 경로, DB 테이블, API, 프론트, 예약 주기와 재처리 범위를 유지한다.

## 2. 적용 설계

- `gold_batch.py`의 `chat_metrics`에 감성 분류 결과를 연결한다. 기존 모드를 기본값으로 유지하고, Gold 전용 설정으로 KcELECTRA를 선택한다. `submit.sh`, 해당 환경 설정 예시와 Spark README에 전달 방법을 추가한다.
- #305에서 검증한 `aetin/kcELECTRA-interview-sentiment-3class@30cc7a0eea98b65690e7e03a8d09b97fe46cc640`의 이용 조건을 확인한다. 체크섬을 검증한 모델·토크나이저·CPU 의존성을 제한된 HDFS 경로에 배치하고 YARN에서 오프라인으로 로드한다.
- Gold YARN 드라이버 컨테이너에서 CPU 추론 프로세스 1개를 실행 단위로 재사용한다. 초기값은 스레드 1개, 배치 16건, 최대 128토큰이다. 분석 대상만 배치로 전달하고 전체 본문을 드라이버 메모리에 모으거나 로그에 남기지 않는다.
- Silver의 마스킹·삭제·공백 제외 규칙과 KST 집계 키를 재사용한다. 메시지별 결과를 기존 긍정·중립·부정 컬럼에 집계하고, 기존 `model_name`·`model_version`에 모델과 고정 리비전을 기록한다.
- KcELECTRA Gold의 드라이버 요청량은 JVM 힙 512 MiB와 오버헤드 1,536 MiB로 총 2,048 MiB다. 기존 30분 주기에 같이 실행한다.
- 첫 추론 요청은 120초, 이후 요청은 60초 안에 응답해야 한다. 시간 초과 시 프로세스를 종료하고 해당 방송의 부분 분류 결과를 폐기한다. 해당 방송만 `no_sentiment`로 적재해 기존 HDFS·DB 감성 결과를 보존하고 채팅 건수 및 기타 지표를 갱신한다. 다음 방송은 새 모델 프로세스로 처리한다.
- 모델의 비정상 종료 및 잘못된 추론 결과는 기존처럼 배치 실패로 처리한다. 채팅 미수집(`sales_only`)과 확인된 0건의 의미를 유지한다.

## 3. 검증 및 인수 조건

- 4411 채팅 505건으로 `GOLD_PREVIEW=1`을 실행한다. 복제 입력과 `/test/` 아래의 Silver·두 Gold 경로를 쓰고 운영 DB 접속 없이 #305 기준인 긍정 92·중립 410·부정 3건과 임시 라벨 57건의 결과를 대조한다.
- 4412와 최대 예상 재처리량에 가까운 데이터에서 삭제·수정·공백·마스킹·KST 자정 경계를 확인한다. 사람이 판정한 부정·애매한 사례를 보강하고, 동일 입력에서 채팅 수·주문·좋아요 집계와 키가 기존 배치와 일치하는지 확인한다.
- 같은 YARN 조건에서 Silver → Gold 전체 시간, 추론 시간·프로세스 최대 RSS, 드라이버 컨테이너 메모리, 워커 CPU·메모리를 각각 측정한다. 큰 입력에서도 25분 제한 내에 끝나고 Bronze가 유지되는지 확인한다. 같은 다중 방송 입력에서 Gold 드라이버 요청량 1,536·2,048 MiB를 비교한다. JVM 힙 512 MiB와 운영 executor 설정을 유지하고, 두 테스트에서 YARN 대기와 Bronze 동시 부하를 기록한다.
- 기존 `test_chat_medallion.py`·`test_unified_gold.py`, 변경 셸의 `bash -n`과 격리 MariaDB 적재를 검증한다. 재실행 시 중복이 없고 DB 일부 적재 실패 시 동일 공개본을 재적재할 수 있어야 한다.
- 로컬에서만 모델 무응답·프로세스 정리·다음 방송 추론을 재현한다. 시간 초과 방송의 이전 감성 값과 이번 지표, 성공 방송의 새 감성 값이 각각 저장되는지 확인한다.

## 4. 운영 반영과 복구

- 구현·검증 후 별도 운영 승인 단계에서 저장소와 gw-01 배포본의 차이를 읽기 전용으로 확인하고 보존할 운영 수정분을 대조한다. 기존 파일·설정을 백업하고 실행 중인 Gold가 끝난 뒤 Gold 타이머만 잠시 멈춘다.
- 검증된 파일과 모델 설정을 반영하고 격리 미리보기를 통과하면 기존 타이머를 재개한다. 첫 정기 실행의 HDFS 공개본, `_DB_COMMITTED`, Admin DB의 지표와 모델 정보, 기존 API·관리자 화면 조회를 대조한다.
- 장애 시 Gold 타이머를 중지하고 직전 파일·설정으로 복원한다. HDFS 공개본과 미적재 실행 ID를 보존하고 재개 전 자동 재적재 대상과 적용 순서를 확인한다. 이미 적재된 모델 결과를 되돌릴 필요가 있으면 영향 키를 확인해 별도 복구를 승인받는다.
