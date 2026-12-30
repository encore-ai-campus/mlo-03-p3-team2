# Spark Gold·채팅 감성 분석 — REVIEW

## 구현과 실제 검증

- `pipeline/spark/`에 Kafka Bronze 스트리밍, CDC keyed Silver snapshot, 종료 방송 Gold 집계, KNU 약한 라벨 기준선을 추가했다.
- [인프라 하드웨어 문서](../../08-infra-hardware.md)에 따라 `gw-01` `.181`에서 `spark-submit --master yarn --deploy-mode cluster`로 실행했다. NameNode·ResourceManager는 `.182`, NodeManager 세 대는 `.183`~`.185`였다.
- Live Debezium connector에 `studio_sessions` 캡처와 `enshora.live.studio-session.v1` 라우팅을 적용했다. connector가 RUNNING인 상태에서 종료 세션 CDC를 확인했다.
- 테스트 방송 `broadcast_id=2`에 테스트 studio session을 추가하고 `ended` 상태로 전이했다. Live 쓰기 API에 사용할 관리자 인증 세션이 없어 테스트 세션은 공유 Live DB에 직접 기록했다. 운영 방송·사용자 데이터는 변경하지 않았다.
- Bronze raw·chat을 격리 HDFS 경로 `/test/enshora-gold-test/`에 적재했다. Silver YARN 앱 `application_1798516806868_0014`와 Gold YARN 앱 `application_1798516806868_0015`가 모두 `SUCCEEDED`로 끝났다.
- Gold는 `enshora_admin.admin_analytics_results`에 방송 2·2026-12-29 행을 upsert했다. 확인 값은 `sold_quantity=0`, `sales_amount=0`, `chat_count=61`, `total_chat_count=61`이다. 결제 완료 주문이 없어 확정 매출은 0이다. KNU 사전 경로가 비어 있어 감성 수와 모델 정보는 `NULL`이다.
- 브랜치 Admin API를 `TestClient`로 실제 Admin DB에 연결해 `GET /api/admin/analytics/results` 응답 `HTTP 200`과 위 행을 확인했다. 이 테스트는 로컬에서 관리자 인증 dependency를 대체했으며 실제 로그인 검증은 포함하지 않는다.
- 운영 `https://admin.enshora.kro.kr/api/admin/analytics/results`는 `404`를 반환했다. 따라서 운영 화면에서 이 행을 보는 검증은 아직 완료되지 않았다. 프론트엔드 `npm run test`와 `npm run build`는 통과했다.

## 구현 중 수정한 오류

- Debezium 시간 필드가 epoch microseconds 숫자로 들어오는 경우를 Silver와 Gold가 timestamp로 변환하도록 보완했다. ISO timestamp 문자열과 epoch milliseconds·seconds도 처리한다.
- YARN driver에서 MariaDB JDBC driver를 못 찾는 문제를 확인했다. 선택한 `MARIADB_JDBC_JAR`를 `--jars`로 전달하고 driver·executor classpath에 넣도록 `submit.sh`를 보완했다. 원격 `bash -n`과 Python compile을 통과했다.

## 미완료 및 운영 전 확인

- 운영 Admin API·프론트엔드 배포 후 Bearer 인증을 포함해 API 응답과 화면 표시를 다시 확인한다. 현재 배포 API 경로가 404라 운영 UI E2E는 미완료다.
- Jenkins 예약·재제출 작업은 만들지 않았다. 스케줄 간격·실패 재시도와 운영 job 권한을 정해야 한다.
- KNU 사전 라이선스를 확인하고 제한 HDFS 경로에 파일을 배치해야 감성 수가 계산된다. 사람 검수 라벨과 고정 test set을 이용한 모델 평가는 구현되지 않았다.
- Admin DB 접속 권한은 운영 전용 최소 권한 계정인지 확인한다. 격리 검증용 HDFS 경로와 테스트 DB 행은 자동 삭제하지 않았다.
- 방송 2 테스트 세션은 Live DB에 남아 있다. HDFS 테스트 경로와 DB 테스트 행을 삭제하는 정리는 이 검증에서 수행하지 않았다.

## 종합 재점검 및 향후 과제 (2026-12-29)

### 직접 확인한 현재 상태

- `kafka-01`의 Live Debezium connector와 task는 `RUNNING`이며, 설정에 `studio_sessions` 캡처와 `enshora.live.studio-session.v1` 라우팅이 포함되어 있다.
- `master-01`은 HDFS DataNode 3개와 YARN 노드 3개를 보고했다. 확인 시점에 YARN 실행 작업은 0개였으므로 Bronze 스트리밍이 상시 동작 중인 상태는 아니다.
- `fastapi-01`, `fastapi-02` 및 운영 Admin 도메인의 OpenAPI에는 신규 pipeline·analytics API 경로가 없고 운영 통계 경로는 `404`였다. DB DDL 적용 기록과 API 배포 상태는 별개다.

### 문서·인프라 계약 정리

- `docs/08-infra-hardware.md`와 실제 클러스터는 Hadoop worker 3대를 가리키지만 `infra/README.md`와 `infra/vm-bootstrap/README.md`의 구축 예시는 worker 2대까지만 설명한다. worker-03(`192.168.0.185`)까지 구축·복구 절차를 맞춘다.
- Kafka 문서에는 `studio_sessions`가 아직 Live connector에 없다는 문장이 남아 있다. 현재 connector 설정과 016 검증 결과에 맞춰 `docs/kafka/README.md`와 `docs/kafka/live.md`를 갱신한다.
- 아키텍처 그림의 커밋 제목은 물리 호스트 6대로 표현하지만, Host 03에 `.161`과 `.162`가 함께 표시되어 전체 호스트는 7대다. `gw-01`의 Kafka 역할도 Debezium Connect(`kafka-01`)와 Spark Kafka 클라이언트로 구분해 표기한다.
- `SPEC.md`의 파이프라인 상태 표를 코드 구현·테스트 검증·운영 연결 상태로 나눠 내부 설명을 일치시킨다.

### 운영화 및 데이터 검증

- Jenkins에 Bronze 상시 작업의 상태 확인·재제출과 Gold 예약 작업을 등록한다. 채팅 Kafka 토픽 보존은 24시간이므로 HDFS Bronze 수집 중단 시 유실 가능성이 있다.
- 운영 Admin API·프론트를 배포하고 설정된 HDFS/YARN/Spark History 주소, 관리자 Bearer 인증, 실제 Gold 결과 화면을 확인한다.
- HDFS ACL, Spark 전용 Admin DB 쓰기 계정, JCEKS 자격 증명을 검증한다.
- Gold의 `sold_quantity`와 `sales_amount`는 결제 완료(`paid`, `paid_at`) 기준이다. 주문 생성·대기 수량이 필요하면 결제 완료 수량 및 매출과 별도 지표로 정의한다. 늦은 결제·환불이 `REPROCESS_DAYS` 밖에서 바뀌는 경우도 검증한다.

### KNU 사전 적용과 모델 검증

- KNU 저장소의 실제 사전 데이터는 아직 HDFS에 배치하거나 Gold에서 사용하지 않았다. 검증 당시 `KNU_LEXICON_PATH`가 비어 감성 결과는 `NULL`이었다.
- `pipeline/spark/knu_lexicon.py`는 `phrase<TAB>integer` 형식과 `-2`~`2` 점수를 기대한다. 원본 파일의 라이선스·인코딩·열 형식을 확인하고 필요하면 변환기를 만든 뒤 격리 경로에서 결과를 검증한다.
- 사전 결과는 약한 라벨 기준선으로 표시하고, 사람 검수 정답과 섞지 않는다. 학습 모델을 만들기 전 방송·시간 기준 고정 평가 데이터, 클래스별 표본 수, Macro F1·클래스별 Recall 승인 기준을 정한다.

## 원복 기준

- Bronze YARN 앱이 실행 중이면 중지하고 Jenkins 재제출 작업을 비활성화한다. 이번 검증 종료 시 Bronze 앱은 중지 상태였다.
- Live connector 설정은 기존 `table.include.list`와 SMT 라우팅에서 `studio_sessions` 항목을 빼면 되돌릴 수 있다. topic은 데이터 보존 확인 후 별도 정리한다.
- Gold 결과 행과 test HDFS 경로는 자동 삭제하지 않는다. 삭제가 필요하면 백업·권한·대상을 확인한 뒤 별도 정리한다.

## 환불·취소 매출 수정

- 취소·환불로 유료 품목이 모두 사라진 날은 결과 행이 없어 기존 매출이 남았다. 결제 시각이 있는 주문 품목으로 날짜를 유지하고 `paid` 상태만 합산해 판매 수량과 금액을 0으로 갱신한다. `paid_at`이 지워지거나 품목이 삭제되어 집계할 행이 사라지면 0으로 갱신할 수 없다.

## 채팅 원문 삭제 보류

- 보존 기간과 다시보기 삭제 연동이 미정이므로 Spark 삭제 작업과 제출 경로를 제거한다. 기존 HDFS 데이터는 보존하며, 정책 확정 후 별도 변경으로 도입한다.

## 운영 수집 복구 점검

- gw-01의 기존 설정은 격리 테스트 경로다. 운영은 hadoop 계정의 ~/enshora-bronze-01에서 별도 기본 경로를 사용한다.
- YARN 앱 0017은 채팅 수집을 시작해 방송 5개의 파티션과 최초 커밋을 만들었다. 0016은 큐 AM 한도로 대기했다.
- 기본 큐 한도는 1GiB다. 두 스트림과 배치 1개를 함께 실행하려면 AM에 총 3GiB가 필요하다. 각 스트림은 executor 1개를 사용한다.
- worker-01~03에서 서로의 호스트명 조회가 실패했다. 실제 앱 로그에서 worker-03 UnknownHostException을 확인했다.
- 원복 시 이번 제출 앱 ID와 이름을 대조한 후 해당 앱만 중지한다. 원문과 체크포인트는 보존한다.
- Jenkins 예약 진입점은 운영 환경 변수를 내보낸 뒤 gw-01에서 bash run_cycle.sh를 실행한다. 두 스트림과 커밋 파일을 확인한 후 Silver와 Gold를 순서대로 제출한다. 커밋 존재만으로 최신 오프셋 도달을 보장하지 않는다.
- Gold는 229번 변경의 환불 정정을 포함해 변경 전 결제일과 종료일도 재계산한다. 주문 품목과 날짜 이력이 남아 있어야 한다.
- gw-01 Spark local[1]에서 check_gold.py를 실행해 환불, 결제일 이동, 대기 주문 제외, 늦은 결제, 빈 방송을 검증했다.
- KNU SentiWord_Dict.txt 14,855행을 메모리에서 읽었다. 14,851행은 공백으로 구분되어 현재 로더(탭 구분)로 읽을 수 없다. 열 받다가 긍정으로 나와 사람 검수 전 평가 정답으로 사용할 수 없다. 감성사전과 머신러닝은 팀 결정으로 보류했으며 원본 형식 지원 수정은 이번 커밋에서 제외했다.
- 프론트 테스트 52건과 빌드, 수정 Python Ruff 검사 및 제출 셸 문법 검사를 통과했다. 운영 DB 쓰기와 인증 화면 확인은 남아 있다.

### 공용 인프라 적용 결과

- worker-01~03의 /etc/hosts에 빠진 두 워커를 각각 추가하고 모든 워커에서 세 이름의 IP를 확인했다. 각 서버의 백업은 /etc/hosts.before-enshora-bronze다.
- master-01의 /opt/hadoop/etc/hadoop/capacity-scheduler.xml을 같은 위치에 .before-enshora-bronze 접미사로 백업했다. 기본 큐 하나인 환경에서 AM 비율을 0.1에서 0.5로 조정하고 refreshQueues 후 3072MiB를 확인했다.
- 원복은 해당 설정과 백업의 차이를 검토하고 이번 변경만 되돌린 뒤 hadoop 계정에서 yarn rmadmin -refreshQueues를 실행한다. 워커 주소를 원복하면 분산 작업이 다시 실패할 수 있다.
- 두 Bronze 모두 RUNNING 및 commits/0 생성 확인. 일반 CDC는 방송, 종료 세션, 주문 v2, 품목 v2, 영상 자산 5개 토픽을 적재했다.
- 스트림 두 개를 유지한 채 YARN 0018 회귀 테스트, 0019 격리 Silver 6개 출력을 확인했다. 테스트 출력은 /test/enshora-recovery-0018 아래에 둔다.
- YARN 0020은 JDBC 호출을 출력으로 대체한 격리 미리보기로 성공했다. 마지막 공통 출력의 upsert 문구와 달리 DB에 쓰지 않았다. 방송 2의 2026-12-29 채팅 61건, 판매 0개, 금액 0원이 기존 Admin DB 결과와 일치했다. 감성은 NULL이다.
- 운영 Bronze 두 앱의 최초 시작 오프셋은 구독 중인 모든 파티션에서 0이었다. 운영 DB 쓰기는 보류했고 Jenkins 예약 등록, 관리자 로그인 후 화면 검증은 남아 있다.

### gw-01 예약 실행

- 공용 Jenkins 대신 gw-01에 enshora-bronze.timer와 enshora-gold-preview.timer를 등록했다. hadoop 계정이 ~/enshora-timers-01의 스크립트를 실행한다.
- Bronze는 2분마다 작업 상태를 확인해 빠진 앱을 재제출한다. 기존 체크포인트를 사용한다.
- Gold 검증은 매시 0분과 30분에 실행한다. 종료 유예 15분, 채팅 재처리 2일, 격리 Silver 경로 /test/enshora-gold-jenkins-preview/silver를 사용한다. GOLD_PREVIEW는 JDBC 저장 전에 반환한다.
- 운영 쓰기 승인을 받은 방송 2번은 별도 일회성 작업에서만 처리한다. 기존 결과를 로컬 JSON으로 백업했다.
- 원복은 두 타이머를 disable --now로 중지한다. 다시 켤 때 enable --now를 사용한다.

### 운영 적재 확인 (2026-12-30)
- 앞서 기록한 Jenkins 예약·재제출 과제는 `gw-01`의 systemd 타이머를 유지하는 것으로 대체했다. Bronze 두 앱은 2분마다 상태를 확인해 없으면 재제출하며 12:34 YARN 재시작 후 약 2분 만에 다시 실행됐다. Gold는 매시 0분·30분에 실행한다. PR #270으로 운영 스크립트와 systemd 타이머·서비스 4개가 [pipeline/script/](../../../pipeline/script/README.md)에 반영됐다.
- 운영 Live 커넥터는 `RUNNING` 상태에서 `studio_sessions`를 발행하며 종료 세션으로 Gold를 집계한다. 15:02 배치 기준 `enshora_admin.admin_analytics_results`는 11행이다. 방송 키 115의 결제 11개·1,044,900원은 User 주문 원본과 일치하며 환불 58,500원은 제외됐다. 방송 4411의 채팅 505건과 4412의 8건은 Live 원본과 일치한다.
- 로그인 후 `/analytics` 화면 수치 확인이 남았다.
