# Spark Gold·채팅 감성 분석 — REVIEW

## 구현과 실제 검증

- `pipeline/spark/`에 Kafka Bronze 스트리밍, CDC keyed Silver snapshot, 종료 방송 Gold 집계, KNU 약한 라벨 기준선, 채팅 보존 정리 잡을 추가했다.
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

- Jenkins에 Bronze 상시 작업의 상태 확인·재제출과 Gold·채팅 정리 예약 작업을 등록한다. 채팅 Kafka 토픽 보존은 24시간이므로 HDFS Bronze 수집 중단 시 유실 가능성이 있다.
- 운영 Admin API·프론트를 배포하고 설정된 HDFS/YARN/Spark History 주소, 관리자 Bearer 인증, 실제 Gold 결과 화면을 확인한다.
- HDFS ACL, Spark 전용 Admin DB 쓰기 계정, JCEKS 자격 증명, 다시보기 삭제 CDC 및 `CHAT_RAW_TTL_DAYS` 정리 실행을 검증한다.
- Gold의 `sold_quantity`와 `sales_amount`는 결제 완료(`paid`, `paid_at`) 기준이다. 주문 생성·대기 수량이 필요하면 결제 완료 수량 및 매출과 별도 지표로 정의한다. 늦은 결제·환불이 `REPROCESS_DAYS` 밖에서 바뀌는 경우도 검증한다.

### KNU 사전 적용과 모델 검증

- KNU 저장소의 실제 사전 데이터는 아직 HDFS에 배치하거나 Gold에서 사용하지 않았다. 검증 당시 `KNU_LEXICON_PATH`가 비어 감성 결과는 `NULL`이었다.
- `pipeline/spark/knu_lexicon.py`는 `phrase<TAB>integer` 형식과 `-2`~`2` 점수를 기대한다. 원본 파일의 라이선스·인코딩·열 형식을 확인하고 필요하면 변환기를 만든 뒤 격리 경로에서 결과를 검증한다.
- 사전 결과는 약한 라벨 기준선으로 표시하고, 사람 검수 정답과 섞지 않는다. 학습 모델을 만들기 전 방송·시간 기준 고정 평가 데이터, 클래스별 표본 수, Macro F1·클래스별 Recall 승인 기준을 정한다.

## 원복 기준

- Bronze YARN 앱이 실행 중이면 중지하고 Jenkins 재제출 작업을 비활성화한다. 이번 검증 종료 시 Bronze 앱은 중지 상태였다.
- Live connector 설정은 기존 `table.include.list`와 SMT 라우팅에서 `studio_sessions` 항목을 빼면 되돌릴 수 있다. topic은 데이터 보존 확인 후 별도 정리한다.
- Gold 결과 행과 test HDFS 경로는 자동 삭제하지 않는다. 삭제가 필요하면 백업·권한·대상을 확인한 뒤 별도 정리한다.

## 환불·취소와 채팅 보존기간 수정

- 취소·환불로 유료 품목이 모두 사라진 날은 결과 행이 없어 기존 매출이 남았다. 결제 시각이 있는 주문 품목으로 날짜를 유지하고 `paid` 상태만 합산해 판매 수량과 금액을 0으로 갱신한다. `paid_at`이 지워지거나 품목이 삭제되어 집계할 행이 사라지면 0으로 갱신할 수 없다.
- TTL 정리 후 남은 원문으로 재집계하면 과거 채팅 수가 줄어들 수 있었다. 채팅 보존기간은 아직 확정되지 않았으며, `gold-batch`에서 `CHAT_RAW_TTL_DAYS`를 비워 두면 모든 날짜의 채팅을 기존 방식으로 집계한다. `purge-chat`을 사용하게 되면 두 작업에 같은 `CHAT_RAW_TTL_DAYS`(1 이상)를 설정한다. 값이 설정되면 Gold 시작 시 KST 기준일을 한 번 계산하고, 그 이전 날짜는 `sales_only`로 판매만 갱신한다. 기준일부터는 채팅 삭제에 따른 감소도 기존 방식으로 반영한다. 이미 줄어든 과거 채팅 수는 복구되지 않으며, 기준일 이전 날짜를 판매 집계로 처음 저장하면 채팅은 `NULL`이다.
- 검증: 로컬 Spark 4.1.4에서 가상 주문·채팅으로 배치 `main()`을 세 번 이어 실행하고 DB 쓰기는 메모리 표로 대체했다. 수정 전 재현된 매출 잔존과 채팅 감소가 수정 후 사라졌고, 부분 취소·채팅 삭제 반영은 유지됐다. `CHAT_RAW_TTL_DAYS`를 비운 경우와 값을 넣은 경우를 모두 확인했다. YARN·HDFS·운영 Admin DB에서는 실행하지 않았다.
