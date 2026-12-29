# Spark 배치·스트리밍 잡

Spark `4.1.4`를 사용하는 `gw-01`에서 제출하고, driver와 executor는 YARN cluster mode에서 실행합니다. `gw-01`에는 데몬을 설치하지 않습니다.

## 작업

| 명령 | 동작 | 운영 방식 |
| --- | --- | --- |
| `./submit.sh bronze-raw` | 방송·세션·User 주문 v2·주문품목 v2·영상 자산 CDC를 HDFS `/bronze/enshora/cdc`에 적재 | YARN 앱 상주, Jenkins가 주기적으로 실행 상태를 확인하고 없으면 재제출 |
| `./submit.sh bronze-chat` | 채팅 CDC에서 필요한 필드만 뽑아 방송별 파티션으로 저장 | YARN 앱 상주, Jenkins가 주기적으로 실행 상태를 확인하고 없으면 재제출 |
| `./submit.sh gold-batch` | Bronze CDC를 keyed Silver snapshot으로 갱신하고, 종료 방송의 일별 판매·채팅·선택적 사전 감성 수를 Admin DB에 upsert | Jenkins 예약 배치로 반복 실행 |
| `./submit.sh purge-chat` | 모든 연결 다시보기가 삭제된 방송의 채팅 파티션 삭제 및 TTL 정리 | Jenkins 예약 배치로 반복 실행 |

채팅 경로에는 `message_id`, `broadcast_id`, 본문, 시각과 Kafka offset만 기록합니다. 주문 CDC의 `user_id`와 스튜디오 세션 CDC의 `operator_user_id`도 일반 Bronze에 쓰기 전에 제거합니다. Spark는 현행 `enshora-user-mariadb-source`의 주문 v2 topic만 읽으며, 기존 v1 Admin 소비 경로는 별도로 유지합니다. 일반 CDC 경로는 채팅 토픽을 포함하지 않습니다.

## gw-01 설정

1. `pipeline/spark/.env.example`을 gw-01의 비공개 `.env`로 복사하고 필요한 값을 채웁니다. 파일 권한은 `chmod 600 .env`로 제한합니다. 이 파일은 Git에 추가하지 않습니다.
2. Kafka/HDFS/YARN 접근이 가능한 `hadoop` 계정으로 환경을 불러옵니다.

```bash
set -a
source /srv/enshora/pipeline/spark/.env
set +a
```

3. HDFS에 데이터·체크포인트·자격 증명 경로를 만듭니다. HDFS 소유자와 ACL은 Spark YARN 실행 계정에 맞춥니다.

```bash
hdfs dfs -mkdir -p /bronze/enshora/cdc /bronze/enshora/chat /checkpoints/enshora /apps/security
hdfs dfs -chmod 750 /bronze/enshora/cdc /checkpoints/enshora
hdfs dfs -chmod 700 /bronze/enshora/chat /apps/security
```

## JDBC 자격 증명

Spark batch는 API를 통하지 않고 결과 테이블만 씁니다. DB 계정에는 `admin_analytics_results`에 필요한 INSERT·UPDATE 권한만 부여하고 운영 Admin 테이블 권한은 주지 않습니다. DB 암호를 `.env`, 명령행 인자, Spark 로그에 넣지 않고 Hadoop JCEKS CredentialProvider에 보관합니다.

```bash
hadoop credential create enshora.admin.db.password \
  -provider jceks://hdfs/apps/security/enshora-admin.jceks
hdfs dfs -chmod 600 /apps/security/enshora-admin.jceks
```

`hadoop credential create`가 암호를 입력하도록 요청합니다. 운영 DB 권한과 JCEKS는 격리 환경에서 확인한 뒤 별도로 준비합니다.

## 제출 순서

1. 현재 테스트 환경에서는 [Kafka 토픽 스크립트](../../infra/kafka/create-topics.sh)의 `enshora.live.studio-session.v1`과 Live Debezium connector의 `studio_sessions` 캡처·토픽 라우팅을 적용하고 실행을 확인했습니다. 새 환경에서는 topic과 connector 설정을 먼저 적용한 뒤 raw stream을 시작합니다.
2. HDFS 보존 경로와 JCEKS를 준비하고 `.env`에 필수값을 둡니다.
3. raw CDC와 채팅 Bronze 앱을 한 번씩 제출합니다. `submit.sh`는 동일 작업 태그의 SUBMITTED/ACCEPTED/RUNNING YARN 앱을 확인하고, 두 앱은 서로 다른 HDFS checkpoint를 씁니다. 제출 명령만으로 감시가 계속되지는 않으므로 Jenkins에 재제출 확인 작업을 등록해야 합니다. 이 저장소 변경에는 Jenkins job 등록이 포함되지 않습니다.

```bash
./submit.sh bronze-raw
./submit.sh bronze-chat
```

4. KNU 사전 파일은 이용 조건 확인 후 제한된 HDFS 경로에 배치하고 `KNU_LEXICON_PATH`를 채웁니다. 파일을 저장소에 넣지 않습니다. 경로가 비어 있으면 감성 결과 컬럼은 `NULL`입니다.
5. `END_GRACE_MINUTES`, `REPROCESS_DAYS`를 격리 데이터로 정한 뒤 Jenkins 예약 작업에서 `gold-batch`를 실행합니다. 배치가 같은 방송을 다시 처리해도 Admin DB unique key `(metric_date, broadcast_key)`에 upsert합니다.

```bash
./submit.sh gold-batch
./submit.sh purge-chat
```

`END_GRACE_MINUTES`와 `REPROCESS_DAYS`가 지난 종료 방송만 선택합니다. 최근 재처리 범위 안의 방송은 반복 집계해 늦은 CDC·결제 업데이트를 반영합니다. chat 지표는 메시지 `sent_at`의 KST 날짜, 유료 매출은 `paid_at`의 KST 날짜에 귀속합니다. 방송별 매출은 `source_broadcast_id`로 연결한 품목만 계산하고 배송비는 제외합니다.

## 결과 해석과 현재 한계

- 결제 시각이 남은 주문은 날짜별로 묶고 현재 상태가 `paid`인 품목만 합산합니다. 모두 취소·환불된 날도 품목이 남아 있으면 판매 수량과 금액을 0으로 갱신합니다. `paid_at`이 지워지거나 주문 품목이 삭제되어 집계할 행이 사라지면 기존 매출을 0으로 갱신할 수 없습니다.
- 채팅 보존기간은 아직 확정되지 않았습니다. `gold-batch`에서 `CHAT_RAW_TTL_DAYS`를 비워 두면 모든 날짜의 채팅을 기존 방식으로 집계합니다. `purge-chat`을 사용하게 되면 두 작업에 같은 `CHAT_RAW_TTL_DAYS`(1 이상)를 설정합니다. 값이 설정되면 Gold는 배치 시작 시 KST 오늘에서 이 일수를 빼 기준일을 정합니다. 기준일 이전에는 원문이 일부 정리되었을 수 있어 판매만 갱신하고, 기준일부터는 채팅 삭제에 따른 감소도 기존 방식으로 반영합니다. 이미 줄어든 과거 채팅 수는 복구되지 않으며, 기준일 이전 날짜가 판매 집계로 처음 저장되면 채팅은 `NULL`입니다.
- KNU 점수는 `knu_lexicon` 출처의 약한 라벨입니다. 이 구현은 사람 검수 라벨로 학습하는 ML 모델을 만들지 않으며, 사전 기준선과 최종 test 성능을 혼동하면 안 됩니다.
- KNU 사전 경로가 없으면 신규 행의 감성 컬럼은 `NULL`입니다. 기존 행은 이전 감성 결과를 보존하고 새 매출·채팅 수만 갱신합니다. `chat_count`와 `total_chat_count`는 계속 계산합니다.
- 방송의 다시보기 자산이 여러 개면 모두 `deleted`된 뒤 방송 채팅 디렉터리를 지웁니다. 해당 방송의 HDFS Gold 결과와 Admin 통계 행은 삭제하지 않습니다.
- 테스트 환경의 Live connector 종료 CDC, YARN Silver·Gold, Admin DB upsert는 테스트 방송 한 건으로 확인했습니다. 운영 Admin API의 통계 경로는 `404`여서 화면 확인은 남아 있습니다. Jenkins job, 운영 DB 최소 권한, HDFS ACL·JCEKS 적용과 원문 보존 정책은 별도 운영 작업입니다.
- Gold는 종료 시각 기준 최근 `REPROCESS_DAYS`일 방송을 반복 계산합니다. 그 범위를 넘긴 방송에 뒤늦게 결제 상태가 바뀌면 다음 집계에 반영되지 않을 수 있으므로, 결제 지연 범위를 측정해 재처리 일수를 정하거나 별도 변경 이벤트 재처리 설계를 추가해야 합니다.

Kafka source dependency는 Spark `spark-sql-kafka-0-10_2.13` package를 받습니다. JDBC는 기본적으로 MariaDB Java client를 `spark-submit --packages`로 받고 YARN driver·executor classpath에 추가합니다. 로컬 jar를 미리 배치했다면 `.env`의 `MARIADB_JDBC_JAR`에 경로를 지정합니다. 이 값은 `spark-submit --jars`로 전달됩니다. 현재 격리 검증 환경에서 사용할 수 있는 캐시 경로는 `/home/hadoop/.ivy2.5.2/jars/org.mariadb.jdbc_mariadb-java-client-3.5.4.jar`입니다.

## 단일 테스트 방송 실행

격리된 DB와 HDFS 경로를 설정한 뒤 gw-01에서 GOLD_BROADCAST_ID=123 ./submit.sh gold-batch를 실행합니다. 123은 Live 방송의 숫자 ID로 바꿉니다. Silver는 공통 입력을 갱신하지만 Gold는 지정 방송만 DB에 씁니다. 종료 CDC가 유예시간을 통과하지 않았거나 결과 행이 없으면 실패합니다. 같은 방송을 다시 실행해 행이 중복되지 않는지 확인하고, Admin API 결과와 관리자 통계 화면의 날짜·방송 키·수치를 대조합니다.
