# gw-01 운영 Spark 시청·상품 조회 반영 — PLAN

- 위험도: R3 | 담당: 이자연 | 상태: 운영 반영 완료 · 관리자 화면 확인 대기
- 작업자 명시적 승인 후 실행. 폴더 이동은 이세훈, 인프라는 조경호와 공유한다.

## 1. 목적과 범위

- [055 폴더 이동](../055-spark-folder-move/PLAN.md)과 [#309 시청·상품 조회 집계](../044-admin-watch-product-metrics/PLAN.md)를 함께 반영해 타이머 중지와 점검을 한 번으로 줄인다.
- 2026-12-31 12:08 KST 확인 기준, #309는 `8b84c7b9`로 병합됐고 Admin API·프론트 배포와 DB 008·009 적용을 마쳤다. 기존 15행은 동일하고 컬럼 추가 후 12:00 배치도 성공했다. gw-01 반영이 남았다.
- 서버의 `/home/hadoop/enshora-timers-01`은 옛 평면 구조다. `bronze_stream.py`, `silver_compact.py`, `gold_batch.py`, `topics.py`는 #309 직전 main과 같다.
- 제외 범위는 전환율, 감성사전, 채팅 원문 정리, `gold_batch.py` 분리다.

## 2. 변경 계약 · 인수 조건 (AC)

- `enshora.live.watch.v1`과 `enshora.catalog.product-view.v2`를 수집해 종료 방송의 날짜별 누적 시청·상품 조회를 기존 Admin DB·API·화면으로 전달한다.
- AC-01. 전환 전 `gold-preview`에서 기존 방송·송출·주문·주문 품목·좋아요 집계를 운영 결과와 대조한다.
- AC-02. `bronze-raw`는 재시작 후 5분 안에 RUNNING이고 새 두 토픽은 offset 0부터 읽는다. 기존 토픽은 중복·누락 없이 이어 읽고 `bronze-chat`은 계속 실행된다.
- AC-03. 전환 후 미리보기에서 시청 수는 방송 4413(12-30) 21건, 4414(12-31) 6건, 4415(12-31) 3건이다. 이후 방송이 생기면 원본을 다시 센다. 종료 방송의 상품 조회는 0건이므로 집계값은 NULL이 정상이다.
- AC-04. 다음 정기 Gold 배치가 완료되고 같은 날짜·방송의 값이 Admin DB·API·화면에서 일치한다.

## 3. 수정 파일 · 검증 · 복구

- 새 버전은 `common/topics.py`, `silver/silver_compact.py`, `spark/gold_batch.py`, `script/submit.sh`(`WATCH_EXCLUDED_IDS` 기본 1)다. `bronze/bronze_stream.py`는 내용이 같고 `admin.env` 변경은 필요 없다.
- 서버의 수정본 `knu_lexicon.py`를 `gold/`에 복사해 유지한다. 저장소 버전은 사용하지 않는다. 서버에만 있는 `purge_chat.py`는 채팅 담당 영역에 그대로 둔다.
- `enshora-bronze.timer`는 2분마다 앱이 없으면 재제출하고, `enshora-gold-production.timer`는 매시 00·30분에 약 2~3분간 배치를 실행한다.
- YARN 태그는 `enshora-bronze-raw-v1`, `enshora-bronze-chat-v1`이다. raw 체크포인트는 `/checkpoints/enshora/bronze-raw-v1`을 이어 쓴다.

- 2026-12-31 12:15 KST에 운영 폴더와 분리한 gw-01 시험 폴더에서 새 폴더 구조와 #309가 병합된 main 코드로 Silver·Gold 미리보기를 실행했다. 결과 7행의 기존 17개 항목은 12:02 운영 Gold와 모두 같았고, 시청·상품 조회는 수집 전이라 NULL이었다.
- 결과는 HDFS `/test/enshora-watch-059-preview`에만 썼으며 운영 DB·Silver·체크포인트는 바꾸지 않았다. 서버 배치 후 미리보기는 3번 절차대로 실행한다.

1. 이세훈과 시간을 맞춘다. 방송이 없고 00·30분 배치가 끝난 직후 시작한다. 미리보기는 운영 배치와 같은 잠금을 쓰므로 다음 00·30분 전에 끝낸다.
2. 서버 파일과 서비스 파일을 백업한다. 옛 평면 파일 옆에 `common`, `bronze`, `silver`, `gold`, `spark`, `script`를 배치해 해시를 대조하고 셸 파일 두 개를 `bash -n`으로 검사한다.
3. 새 구조로 `gold-preview`를 한 번 실행해 AC-01을 확인한다. 두 미리보기 모두 운영 DB에 쓰지 않고, 결과는 `/test/enshora-gold-jenkins-preview/gold/analytics-daily/preview-*`에서 읽는다. 이때 시청·상품 조회는 아직 NULL이다.
4. 두 타이머를 끄고 진행 중인 배치가 없음을 확인한다. `bronze-raw`만 종료하고 체크포인트를 복사해 백업한다.
5. root 권한으로 서비스 두 개의 `ExecStart`만 `pipeline/script/`의 서비스 파일과 같이 `script/run_cycle.sh` 경로로 바꾸고 `daemon-reload`한다. 파일 소유자와 권한은 유지하고, 꺼져 있는 `enshora-gold-preview` 서비스는 바꾸지 않는다. 평면 `topics.py`도 새 버전으로 교체한 뒤 Bronze 타이머만 켠다.
6. AC-02를 확인하고 `gold-preview`를 다시 실행해 AC-03을 대조한다. 격리 시험에서는 두 토픽을 0번부터 읽었고 기존 토픽의 중복·누락이 없었다.
7. 대조 결과가 맞을 때만 Gold 타이머를 켠다. `Persistent=true`라서 멈춘 동안 놓친 배치가 있으면 켜는 즉시 실행된다. 이 첫 배치에서 AC-04를 확인한다.

- 운영 체크포인트 복제본 시험은 생략하는 것으로 제안한다. 040에서 새 체크포인트로 시험한 뒤 같은 절차로 운영에 토픽 2개를 추가했고, 이번 격리 시험도 같은 결과였다. 이 판단은 승인할 때 함께 확인한다.
- 중단 기준은 미리보기 값 불일치, raw가 5분 안에 RUNNING에 도달하지 못한 경우, 기존 토픽 offset이 이어지지 않는 경우다. Gold 타이머를 켜지 않는다.
- raw 재시작 전에는 타이머를 멈춘 상태에서 교체한 서비스와 평면 `topics.py`를 백업본으로 복구하고 경로를 다시 읽힌 뒤 기존 일정으로 복귀한다.
- raw 재시작 후에는 타이머를 멈추고 서비스 경로만 되돌린다. 평면 `topics.py`는 새 버전을 유지한다. [040 시험](../040-bronze-like-topics/REVIEW.md)에서 토픽을 줄이면 `failOnDataLoss`로 실패했고 다시 추가해도 복구되지 않았다.
- 옛 Gold를 다시 켜기 전 `_DB_COMMITTED`가 없는 새 스키마 공개본을 확인한다. 있으면 옛 코드는 읽을 수 없으므로 공개본을 보존하고 처리 순서를 정할 때까지 Gold를 멈춘다.
- 옛 평면 파일과 DB 컬럼은 보존한다. 체크포인트·Bronze를 삭제하거나 백업본으로 바꾸지 않는다. 이미 적재된 `watch_count` 정정은 별도 승인을 받는다.
