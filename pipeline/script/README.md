# Spark 제출과 예약 실행

Spark `4.1.4`를 사용하는 `gw-01`에서 제출하고, driver와 executor는 YARN cluster mode에서 실행합니다. `gw-01`에는 데몬을 설치하지 않습니다.

## 작업

아래 명령은 `pipeline/script/`에서 실행합니다.

| 명령 | 동작 | 운영 방식 |
| --- | --- | --- |
| `./submit.sh bronze-raw` | 방송·세션·User 주문 v2·주문품목 v2·영상 자산·좋아요·방송 상품 CDC를 HDFS `/bronze/enshora/cdc`에 적재 | YARN 앱 상주, `gw-01`의 systemd 타이머가 2분마다 상태를 확인해 앱이 없으면 재제출 |
| `./submit.sh bronze-chat` | 채팅 CDC에서 필요한 필드만 뽑아 방송별 파티션으로 저장 | YARN 앱 상주, `gw-01`의 systemd 타이머가 2분마다 상태를 확인해 앱이 없으면 재제출 |
| `./submit.sh gold-batch` | Silver를 갱신하고 채팅·감성·주문의 통합 Gold를 HDFS에 공개한 뒤 공개본을 읽어 Admin DB에 upsert | `gw-01`의 systemd 타이머로 매시 0분·30분 실행 |
| `python3 run_search_cycle.py` | 방송 Gold 성공 후 검색 Bronze를 HDFS에 적재하고 검색 Gold 상위 8개를 User DB에 반영 | 전용 systemd 타이머가 매시 01분·31분에 회차 확인 |

일반 CDC와 채팅 Bronze는 1분 간격으로 저장합니다. `RAW_TOPICS`에서 토픽을 빼면 기존 체크포인트로는 앱이 실패하고, 다시 넣어도 복구되지 않으므로 토픽을 빼지 않습니다.

채팅 경로에는 `message_id`, `broadcast_id`, 본문, 시각과 Kafka offset만 기록합니다. 좋아요 CDC의 `user_id`와 삭제 이벤트(`op=d`)는 원본 그대로 남깁니다. 주문 CDC의 `user_id`와 스튜디오 세션 CDC의 `operator_user_id`는 일반 Bronze에 쓰기 전에 계속 제거합니다. Spark는 현행 `enshora-user-mariadb-source`의 주문 v2 topic만 읽으며, Admin 실시간 집계는 별도 소비 경로를 사용합니다. 일반 CDC 경로는 채팅 토픽을 포함하지 않습니다.

종료 방송의 채팅은 다음 경로로 처리합니다.

1. `/bronze/enshora/chat/broadcast_id=<ID>/ingest_date=<KST 수집일>/`에서 보존된 채팅 CDC를 읽습니다.
2. `/silver/enshora/chat/broadcast_id=<ID>/`에 메시지 ID별 최신 상태를 씁니다. Silver에는 정리한 본문, 파싱한 발송 시각, 집계·분석 가능 여부를 기록합니다. 삭제 이벤트는 본문 없이 남깁니다. 채팅 Silver 디렉터리는 Hadoop 실행 계정에만 허용합니다.
3. `HDFS_CHAT_GOLD_ROOT`(기본 `/gold/enshora/chat-daily`)의 `metric_date=<KST 발송일>/broadcast_id=<ID>/`에 채팅 통계와 사전 버전을 씁니다. 완성된 Parquet을 다시 읽어 주문 지표와 결합합니다.
4. 통합 결과는 `HDFS_ANALYTICS_GOLD_ROOT`(기본 `/gold/enshora/analytics-daily`)의 `<실행 ID>/metric_date=<KST 집계일>/`에 Parquet으로 공개합니다. 주문만 있는 날도 포함합니다. 좋아요는 방송 종료일 행에 기록하고, 채팅 수집 여부와 감성 실행 여부에 따라 적재 모드를 기록합니다.
5. 공개된 통합 Gold를 읽어 `(metric_date, broadcast_key)`로 upsert하며, 모든 모드가 성공하면 실행 경로에 `_DB_COMMITTED`를 남깁니다. 일부 모드만 성공했더라도 다음 배치는 같은 실행 ID와 집계 시각으로 다시 적재합니다.

누적 시청은 `enshora.live.watch.v1`의 생성 CDC를 Bronze에서 읽습니다. Silver에서 시청 ID 기준으로 중복을 제거하고, `WATCH_EXCLUDED_IDS`에 지정한 시험 기록을 제외합니다. 종료 방송은 시청 시작일(KST)별로 집계하며, 시청 기록만 있는 날도 Gold에 포함합니다. Admin DB는 `008_admin_analytics_watches.sql`을 먼저 적용해야 합니다. 수집 범위가 증명되지 않은 빈 날짜는 NULL로 두고, 재적재 시 기존 시청 수를 유지합니다.

상품 조회는 `enshora.catalog.product-view.v2`의 생성 CDC를 읽고 Silver `product_views`에서 `view_id` 중복을 제거합니다. 종료 방송의 다시보기 조회까지 조회일(KST)별로 집계하며, 클립과 상시 반복 라이브는 제외합니다. 과거 기록은 백필하지 않습니다. 시청·상품 조회만 있는 날은 기존 `watch_only` 모드로 적재하며, 새 집계가 NULL인 열은 기존 값을 유지합니다. Admin API와 Spark 배포 전에 `009_admin_analytics_product_views.sql`을 적용합니다.

운영 Bronze에 시청 토픽을 추가하기 전에는 기존 체크포인트를 복제한 격리 경로에서 새 파티션과 기존 오프셋을 확인합니다. 토픽을 추가한 운영 체크포인트에서 해당 토픽을 제거하지 않습니다. API·화면·Gold를 롤백할 때 Bronze 수집 버전은 유지합니다. 이전 Gold 집계로 복구할 때는 미적재된 새 스키마 공개본을 보존하고 처리 순서를 정합니다.

같은 방송을 다시 처리하면 채팅 Gold의 해당 파티션을 교체합니다. 삭제 이벤트로 마지막 채팅이 사라지면 0으로 반영하며, 채팅 입력이 없는 날에는 DB의 기존 채팅·감성 값을 보존합니다. 미적재 통합 Gold는 완료 마커가 생길 때까지 보존합니다. 원복은 이전 배치 버전으로 전환합니다. 채팅 원문 자동 정리는 현재 운영 정책상 보류 상태입니다.

## gw-01 설정

1. `pipeline/script/.env.example`을 gw-01의 비공개 `.env`로 복사하고 필요한 값을 채웁니다. 파일 권한은 `chmod 600 .env`로 제한합니다. 이 파일은 Git에 추가하지 않습니다.
2. Kafka/HDFS/YARN 접근이 가능한 `hadoop` 계정으로 환경을 불러옵니다.

```bash
set -a
source /srv/enshora/pipeline/script/.env
set +a
```

3. HDFS에 데이터·체크포인트·자격 증명 경로를 만듭니다. HDFS 소유자와 ACL은 Spark YARN 실행 계정에 맞춥니다.

```bash
hdfs dfs -mkdir -p /bronze/enshora/cdc /bronze/enshora/chat /checkpoints/enshora /apps/security
hdfs dfs -chmod 750 /bronze/enshora/cdc /checkpoints/enshora
hdfs dfs -chmod 700 /bronze/enshora/chat /apps/security
```

## 인기 검색어 파이프라인

1. 배포 승인 후 Kafka 호스트에서 `bash infra/kafka/create-topics.sh search`로 `enshora.catalog.search-event.v1` 토픽을 만듭니다. 메시지 키는 이벤트 UUID이고, 보존 기간은 7일입니다.
2. [검색 순위 환경 예시](search.env.example)를 `gw-01`의 `/etc/enshora-search-keywords/pipeline.env`에 배치합니다. User DB 계정은 `popular_keywords`의 `SELECT`, `INSERT`, `UPDATE` 권한을 사용하며 비밀번호는 전용 JCEKS에 저장합니다.
3. 전환 시 기존 `enshora-search-bronze.timer`와 `enshora-search-keywords.timer`를 끄고, 템플릿 서비스 `enshora-search@bronze-search.service`·`enshora-search@gold-keywords.service`와 기존 검색 YARN 앱의 종료를 확인합니다. 활성 앱은 `enshora-bronze-search-v1`·`enshora-gold-keywords-v1` 태그로 확인합니다. 기존 검색 HDFS 경로와 체크포인트를 보존합니다.
4. `/home/hadoop/enshora-search-keywords/` 아래에 `pipeline/` 구조를 유지해 배치합니다. 새 `enshora-search-keywords.service`와 `enshora-search-keywords.timer`를 시스템 유닛 위치에 설치하고 `sudo systemctl daemon-reload`를 실행합니다.
5. 기존 순위를 백업하고 `sudo systemctl enable --now enshora-search-keywords.timer`를 실행합니다. User API의 `SEARCH_EVENTS_ENABLED=true`에서 발행한 이벤트가 첫 성공 회차에 HDFS와 인기 검색어에 반영되는지 확인합니다.

검색 타이머는 00분·30분 기준 회차의 방송 Gold 성공과 해당 방송 YARN 앱 종료를 확인합니다. 완료 후 검색 Bronze가 기존 체크포인트부터 Kafka 이벤트를 읽고 적재에 성공하면 종료합니다. 이어 검색 Gold가 고정된 `[기준 시각 - 24시간, 기준 시각)`을 집계합니다.

다음 방송 회차 2분 전이 검색 배치 실행 시한입니다. 시작 시한은 그보다 90초 빠릅니다. 방송 Gold가 실패하거나 검색 Bronze·Gold가 완료되지 않으면 직전 순위를 보존합니다. 중단 시 검색 회차 태그(`enshora-search-keywords-<기준 epoch>`)로 해당 YARN 앱만 정리합니다.

롤백할 때는 새 검색 타이머와 서비스를 중지하고 해당 검색 YARN 앱 종료를 확인합니다. HDFS Parquet, 체크포인트와 현재 순위를 보존합니다. 이전 상시 수집 복귀는 방송 Gold에 필요한 YARN 자원이 확보된 경우에 진행합니다.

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
3. raw CDC와 채팅 Bronze 앱을 한 번씩 제출합니다. `submit.sh`는 동일 작업 태그의 SUBMITTED/ACCEPTED/RUNNING YARN 앱을 확인하고, 두 앱은 서로 다른 HDFS checkpoint를 씁니다. 운영에서는 `gw-01`의 systemd 타이머가 2분마다 두 앱의 상태를 확인해 없으면 재제출합니다. 12:34 YARN 재시작 후 약 2분 만에 Bronze가 다시 실행됐습니다.

```bash
./submit.sh bronze-raw
./submit.sh bronze-chat
```

4. 기본 `GOLD_SENTIMENT_MODE=legacy`는 기존 KNU 사전 설정을 사용합니다. KNU 사전 파일은 이용 조건 확인 후 제한된 HDFS 경로에 배치하고 `KNU_LEXICON_PATH`를 채웁니다. 경로가 비어 있으면 감성 결과 컬럼은 `NULL`입니다.
5. `gw-01`의 systemd 타이머가 매시 0분·30분에 운영 Gold를 실행합니다. 설치와 중지 방법은 [예약 실행](#예약-실행)에 있습니다. `run_cycle.sh`의 `gold-production`은 운영 DB에 저장하고, `gold-preview`는 DB에 저장하지 않습니다. `END_GRACE_MINUTES`와 `REPROCESS_DAYS`의 기본값은 각각 15분과 2일입니다. 배치가 같은 방송을 다시 처리해도 Admin DB unique key `(metric_date, broadcast_key)`에 upsert합니다.

```bash
./submit.sh gold-batch
```

종료 후 `END_GRACE_MINUTES`가 지나고 송출 중인 세션이 없는 방송을 선택합니다. 채팅은 최근 `REPROCESS_DAYS` 이내 또는 지정 방송만 재처리합니다. chat 지표는 메시지 `sent_at`의 KST 날짜, 유료 매출은 `paid_at`의 KST 날짜에 귀속합니다. 방송별 매출은 `source_broadcast_id`로 연결한 품목만 계산하고 배송비는 제외합니다.

## 예약 실행

Bronze는 2분마다 YARN 앱 상태를 확인하고 실행 중이 아니면 재제출합니다.
Gold는 매시 0분·30분에 실행됩니다. `gold-production`은 운영 DB에 저장하고 `gold-preview`는 DB에 저장하지 않습니다.
종료 유예는 기본 15분이며 채팅 재처리 기간은 기본 2일입니다.

| 파일 | 역할 |
| --- | --- |
| `run_cycle.sh` | 실행 모드를 선택하고 같은 폴더의 `submit.sh` 호출 |
| `submit.sh` | 단계별 폴더의 코드를 묶어 YARN에 제출 |
| `.env.example` | 직접 제출할 때 쓰는 환경 설정 예시 |
| `enshora-bronze.service` | hadoop 계정으로 Bronze 상태 확인 및 재제출 |
| `enshora-bronze.timer` | Bronze 실행 예약 |
| `enshora-gold-production.service` | hadoop 계정으로 운영 Gold 실행 |
| `enshora-gold-production.timer` | 운영 Gold 실행 예약 |
| `submit_security.sh` | 보안 Bronze·Silver·Gold를 YARN에 제출. `ADMIN_JDBC_URL`이 있으면 Admin DB에도 적재 |
| `enshora-security-gold.service` | hadoop 계정으로 보안 3단계를 차례로 실행 |
| `enshora-security-gold.timer` | 매시 10분·40분 보안 집계 예약. `gw-01`에 적용 |
| `admin.env.example` | 운영 Gold DB 접속 설정 예시 |

저장소의 `pipeline/` 아래 `common/`, `bronze/`, `silver/`, `gold/`, `script/`를 폴더 구조 그대로 서버의 `/home/hadoop/enshora-timers-01/` 아래에 둡니다. `submit.sh`가 옆 폴더의 코드를 찾으므로 파일을 한 폴더에 모으면 제출이 실패합니다. 유닛 4개는 `/etc/systemd/system/`에 둡니다.
서버의 `gold/knu_lexicon.py`는 보류 중인 감성사전 형식을 지원하는 수정본이므로 저장소 파일로 덮어쓰지 않습니다.
`enshora-gold-preview` 유닛은 서버에 남아 있으나 예약 대상에서 제외되어 있으며 저장소에는 포함하지 않았습니다.

> 2026-12-31에 새 폴더 구조를 서버에 반영했습니다([061 기록](../../docs/changes/061-gw01-watch-rollout/REVIEW.md)). `gold_batch.py`를 나눈 변경은 아직 반영하지 않아 서버는 `spark/gold_batch.py`를 실행합니다. 새 `submit.sh`만 따로 복사하지 말고 [066 계획](../../docs/changes/066-gold-batch-split/PLAN.md)의 순서대로 함께 교체합니다.

### 설치·확인·중지

1. 기존 서버 파일을 먼저 백업하고 저장소 파일과 비교한 뒤 교체합니다.
2. 예시를 참고해 `/etc/enshora-gold/admin.env`를 만들고 root 소유, 권한 `600`으로 설정합니다. DB 암호는 Hadoop CredentialProvider에 둡니다.
3. gw-01에서 유닛을 다시 읽고 두 타이머를 활성화한 뒤 일정과 로그를 확인합니다.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now enshora-bronze.timer enshora-gold-production.timer
systemctl list-timers enshora-bronze.timer enshora-gold-production.timer
sudo journalctl -u enshora-bronze.service -u enshora-gold-production.service -n 50
```

예약 실행을 중지하려면 두 타이머를 비활성화합니다. YARN에서 이미 실행 중인 Bronze 앱은 계속 실행됩니다.

```bash
sudo systemctl disable --now enshora-bronze.timer enshora-gold-production.timer
```

## 검증 코드 실행

`pipeline/` 코드를 바꾼 PR에서는 [GitHub가 자동으로 실행](../../.github/workflows/pipeline-checks.yml)합니다. 아래는 직접 실행하는 방법입니다.

검증 코드가 다른 폴더의 코드를 불러오므로 `pipeline/`에서 경로를 지정해 실행합니다. 나머지 검증 파일도 같은 방식입니다.

```bash
PYTHONPATH=common:silver:gold spark-submit --master 'local[2]' validation/check_gold.py
```

## 결과 해석과 현재 한계

- Gold는 방송별 KST 결제일의 총결제액·결제 주문 수, 환불일의 환불액·환불 주문 수, 결제 전 취소일의 취소 주문 수를 집계합니다.
- 새 Gold 배치를 실행하기 전에 `backend/admin/sql/006_admin_analytics_sales.sql`을 먼저 적용해야 합니다.
- 좋아요 열이 없는 Admin DB에는 `backend/admin/sql/007_admin_analytics_likes.sql`을 먼저 적용합니다.

- 채팅 원문 보존 기간과 다시보기 삭제 연동은 정책 확정 후 별도로 논의합니다.
- KNU 점수는 `knu_lexicon` 출처의 약한 라벨입니다. 이 구현은 사람 검수 라벨로 학습하는 ML 모델을 만들지 않으며, 사전 기준선과 최종 test 성능을 혼동하면 안 됩니다.
- KNU 사전 경로가 없으면 신규 행의 감성 컬럼은 `NULL`입니다. 기존 행은 이전 감성 결과를 보존하고 새 매출·채팅 수만 갱신합니다. `chat_count`와 `total_chat_count`는 계속 계산합니다.
- 운영 Live 커넥터가 발행한 종료 세션으로 Gold를 집계했으며, 15:02 배치 기준 `enshora_admin.admin_analytics_results`에 11행을 확인했습니다. 로그인 후 `/analytics` 화면 수치 확인이 남아 있습니다. 운영 DB 최소 권한, HDFS ACL·JCEKS 적용과 원문 보존 정책은 별도 운영 작업입니다.
- Silver의 `payment_dates`는 주문 CDC의 변경 전후 결제일을 보존합니다. 보존된 주문과 품목으로 모든 종료 방송의 결제 금액을 재계산하며 마지막 결제가 환불된 날짜도 0으로 정정합니다. 종료일은 결제가 없어도 표시하고 채팅이 없는 날짜에는 기존 채팅 값을 유지합니다. 원본 이력이 유실되거나 품목 연결이 삭제된 경우 재구성이 제한됩니다.
- 방송 연결이 없는 주문, 종료되지 않은 라이브, 스튜디오 송출 세션이 없는 다시보기의 결제는 Gold 매출에 포함되지 않습니다.

Kafka source dependency는 Spark `spark-sql-kafka-0-10_2.13` package를 받습니다. JDBC는 기본적으로 MariaDB Java client를 `spark-submit --packages`로 받고 YARN driver·executor classpath에 추가합니다. 로컬 jar를 미리 배치했다면 `.env`의 `MARIADB_JDBC_JAR`에 경로를 지정합니다. 이 값은 `spark-submit --jars`로 전달됩니다. 현재 격리 검증 환경에서 사용할 수 있는 캐시 경로는 `/home/hadoop/.ivy2.5.2/jars/org.mariadb.jdbc_mariadb-java-client-3.5.4.jar`입니다.

## KcELECTRA 감성분석

- [고정 모델 리비전](https://huggingface.co/aetin/kcELECTRA-interview-sentiment-3class/tree/30cc7a0eea98b65690e7e03a8d09b97fe46cc640)의 모델·토크나이저를 내려받습니다. 이용 조건과 가중치 SHA-256은 배치 코드 및 [검증 기록](../../docs/changes/047-chat-kcelectra-gold/REVIEW.md)과 대조합니다.
- YARN 워커와 호환되는 Linux CPU 환경을 준비합니다. 검증에 사용한 의존성은 PyTorch CPU 2.5.1과 Transformers 4.49.0입니다. `runtime/bin/python`을 실행하면 이 환경이 로드되도록 구성하고, 같은 아카이브 루트의 `model/`에 `model.safetensors`, 모델 설정, 토크나이저 파일을 넣습니다.
- 아카이브는 `tar -czf kcelectra.tar.gz -C <준비-디렉터리> runtime model`로 만듭니다. 버전별 제한된 HDFS 경로에 올리고, `KCELECTRA_HDFS_ARCHIVE=hdfs:///.../kcelectra.tar.gz`, `GOLD_SENTIMENT_MODE=kcelectra`로 지정합니다. 런타임과 모델 파일은 제한된 HDFS에 보관합니다.
- Gold 드라이버는 모델을 오프라인으로 로드하고, CPU 스레드 1개와 최대 128토큰으로 추론합니다. `KCELECTRA_BATCH_SIZE` 기본값은 16입니다. KcELECTRA 모드의 드라이버 JVM 힙은 512 MiB이고 `KCELECTRA_DRIVER_OVERHEAD_MIB` 기본값은 1,536 MiB로, 총 2,048 MiB를 요청합니다.
- 첫 추론 요청은 120초, 이후 요청은 60초 안에 응답해야 합니다. 시간 초과가 난 방송은 `no_sentiment`로 적재합니다. 기존 채팅 Gold와 Admin DB의 감성 값은 보존하고 채팅 건수와 기타 지표를 갱신합니다. 다음 방송은 추론 프로세스를 새로 시작합니다.
- 추론에 실패하면 해당 방송의 채팅 Gold 파티션 교체와 이번 통합 Gold 공개·DB 적재를 중단합니다. 기존 모드로 복원할 때는 `GOLD_SENTIMENT_MODE=legacy`를 사용합니다.

## 단일 테스트 방송 실행

DB에 쓰지 않고 HDFS 결과를 검증하려면 `GOLD_PREVIEW=1`, `GOLD_BROADCAST_ID`, `HDFS_SILVER_ROOT`, `HDFS_CHAT_GOLD_ROOT`, `HDFS_ANALYTICS_GOLD_ROOT`를 지정해 `gold-batch`를 실행합니다. `.env`를 불러온 경우에도 Silver·두 Gold 경로를 `/test/` 아래 별도 경로로 명시합니다.

격리된 DB와 HDFS 경로를 설정한 뒤 gw-01에서 GOLD_BROADCAST_ID=123 ./submit.sh gold-batch를 실행합니다. 123은 Live 방송의 숫자 ID로 바꿉니다. Silver는 공통 입력을 갱신하지만 Gold는 지정 방송만 DB에 씁니다. 종료 CDC가 유예시간을 통과하지 않았거나 결과 행이 없으면 실패합니다. 같은 방송을 다시 실행해 행이 중복되지 않는지 확인하고, Admin API 결과와 관리자 통계 화면의 날짜·방송 키·수치를 대조합니다.

## 공개된 Gold 재적재

DB 오류를 해소한 뒤 gw-01에서 `GOLD_REPLAY_RUN_ID=<미적재 실행 ID> ./submit.sh gold-batch`를 실행합니다. 실행 ID는 공개 경로의 마지막 디렉터리 이름입니다. 이 모드는 Silver 갱신 없이 기존 Parquet을 읽으며, 미리보기나 이미 DB에 반영된 실행 ID는 거부합니다. 재적재와 정기 배치는 같은 잠금을 사용합니다.
