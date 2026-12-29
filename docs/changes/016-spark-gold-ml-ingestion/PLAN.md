# Spark Gold 통계와 방송별 채팅 감성 분석 — PLAN

- 위험도 R3 · 담당 파이프라인·Live·Admin · 상태 테스트 방송으로 YARN→Admin DB와 브랜치 API 1차 검증 완료, 운영 API·화면 배포 및 Jenkins 작업 대기

## 1. 목표와 확인된 현재 상태

- 목표 흐름: Live/User/Video 소유 DB → Debezium CDC → Kafka → Spark Streaming/HDFS Bronze·Silver → 종료 방송 Gold·감성 배치 → `enshora_admin` → Admin API :8100 → Vue. Video API는 :8200이다.
- 실제 인프라 문서에서 `gw-01`은 Hadoop/Spark 클라이언트 전용이며 데몬을 띄우지 않는다. YARN cluster mode로 제출한다.
- Live는 `studio_sessions.stream_status='ended'`, `ended_at`를 기록한다. 실제 Debezium connector에 해당 테이블 캡처와 `enshora.live.studio-session.v1` 라우팅을 적용하고 테스트 종료 이벤트가 HDFS까지 가는 것을 확인했다.
- 실제 Debezium Connect의 User 주문·주문품목 `.v2` topic을 Spark가 구독한다. 기존 v1 Admin 소비 경로는 바꾸지 않았다.
- User checkout은 `pending` 주문을 만든다. `paid`와 `paid_at`를 만드는 결제 흐름은 아직 없다.
- `pipeline/spark/`의 Bronze·Silver·Gold를 테스트 방송 2로 YARN에서 실행해 Admin DB upsert를 확인했다. 사람 검수 라벨과 학습 모델은 아직 없다. KNU는 범용 단어 자원이며 라이브커머스 검증 데이터는 아니다.
- 범위는 방송 종료 후 오프라인 분석·후보 평가다. 실시간 감성 모델 서빙은 현재 `INTENT.md` 범위 밖에 둔다.

## 2. MSA 이벤트와 적재 흐름

- Live가 `studio_sessions`를 계속 단독 소유한다. 실제 connector의 `table.include.list`와 라우팅을 확장해 `enshora.live.studio-session.v1`을 발행한다. Silver의 최신 세션 상태가 `ended`이고 `ended_at`이 유예시간을 지난 방송을 집계 대상으로 잡는다. 같은 방송의 세션이 여러 개여도 방송 ID 기준으로 한 번 처리한다.
- User의 주문·주문 품목, Live의 채팅·방송, Video의 영상 자산 토픽을 Spark 전용 consumer group으로 읽는다. 서비스 API끼리 직접 조회하거나 교차 DB 조인하지 않는다.
- Spark Structured Streaming은 CDC를 재시작 가능한 checkpoint와 함께 HDFS에 적재한다. 채팅 Bronze는 방송별 파티션에 필요한 열만 보관하고 사용자 ID는 저장하지 않는다. 주문 CDC의 `user_id`와 스튜디오 세션 CDC의 `operator_user_id`도 일반 Bronze에 쓰기 전에 제거한다. Gold 예약 배치는 키별 최신 CDC 상태를 Silver snapshot으로 다시 만들고 그 snapshot과 chat Bronze로 결과를 계산한다.
- Live·Video·User는 각자의 원본과 CDC만 관리한다. Spark가 파생 집계를 계산하고 제한된 JDBC 계정으로 결과 테이블만 upsert하며 Admin API는 `enshora_admin`만 읽는다.

## 3. 감성 라벨과 데이터 보존

- KNU 사전으로 긍정·중립·부정 점수와 사전 버전을 붙이는 기준선을 만든다. 이 결과는 `knu_lexicon` 출처의 약한 라벨로 구분하고 사람이 확인한 정답과 섞지 않는다. 모호한 점수는 미분류로 둔다.
- KNU만으로 과대평가를 막을 수 없다. KNU 라벨로 학습하고 같은 사전 라벨로 시험하면 사전 규칙을 따라 하는 정도만 측정한다. 최종 성능은 별도 사람이 검수한 test 라벨로 평가한다.
- 사전 파일은 저장소에 복사하기 전에 라이선스를 확인한다. 현재 GitHub 파일 목록·README에서 명시적 라이선스를 확인하지 못했으므로 반입은 보류한다.
- 채팅 원문은 HDFS Bronze에 두되 접근 권한을 제한하고 분석에 불필요한 사용자 식별자는 제거한다. Video CDC에서 방송에 연결된 다시보기 자산이 모두 `deleted`가 되면 해당 방송 원문과 텍스트가 든 파생 파일을 삭제한다.
- 다시보기 자산이 없거나 삭제 CDC가 누락될 때를 막기 위해 `CHAT_RAW_TTL_DAYS` 최대 보존기간도 둔다. 일수는 회의 후 설정한다. 집계 숫자만 유지할지, 검수 라벨도 언제 삭제할지는 데이터 보존 계약에서 함께 정한다.

## 4. 데이터 분리와 후보 모델

- 같은 `broadcast_id`의 채팅은 train·validation·test 사이에 나누지 않는다. 방송을 `ended_at` 시간순으로 그룹 분리해 과거 방송은 학습, 이후 방송은 검증·최종 시험에 둔다.
- test 방송과 사람이 검수한 정답 라벨은 고정 평가용으로 잠근다. 승인 모델은 모든 새 방송에 추론하고, test 라벨은 학습 데이터에 추가하지 않는다.
- 방송 종료 후 Gold와 최신 승인 모델 추론은 매 방송 배치로 실행한다. 사람 검수 라벨이 설정 기준량에 도달하고 클래스별 표본도 평가 가능한 경우에만 별도 후보 학습을 실행한다. 검수 정답이 모이기 전에는 KNU 기준선만 제공하고 학습 모델이라고 표시하지 않는다.
- 후보는 고정 test에서 macro-F1·긍정/중립/부정 recall을 승인 모델과 비교한다. 초기 수치 기준·최소 라벨 수·검수 방식은 실데이터와 역할 협의 후 설정하며, 통과 전 운영 활성 모델은 바꾸지 않는다.

## 5. Spark 실행과 Gold 의미

- Bronze 연속 적재 앱과 종료 방송 배치는 모두 `gw-01`에서 `spark-submit --master yarn --deploy-mode cluster`로 YARN에 제출한다. 앱 driver를 `gw-01` 데몬으로 상주시켜 인프라 문서의 gateway 역할을 바꾸지 않는다.
- Jenkins는 제출·상태 확인·실패 재시도·배포를 조정한다. 종료 이벤트마다 무한 실행 Jenkins 작업을 만들지 않고, 예약 실행이 HDFS의 미처리 종료 세션을 묶어 배치하는 형태로 시작한다. 실행 간격과 재시도 한도는 설정으로 남긴다.
- Gold 유료 매출은 `orders.status='paid'`와 `paid_at`가 있는 주문 품목만 계산하고, KST 기준 `paid_at` 날짜에 귀속하며 배송비는 제외한다. 품목 금액은 주문 시점 `list_price_snapshot`, `discount_rate_snapshot`에 User `calc_sale_price`의 10원 단위 반올림 규칙을 적용한 뒤 수량을 곱한다. 방송별 집계는 `source_broadcast_id`로 귀속한다. 최근 종료 방송만 재처리하므로 결제 상태가 `REPROCESS_DAYS` 밖에서 바뀌면 누락될 수 있다.
- 결제 전 주문액을 보여줄 경우 `주문 요청 금액`으로 따로 표시하며 매출로 합산하지 않는다. 환불·취소 반영은 결제 흐름 확정 시 정의한다.
- 날짜별 Gold는 기존 `admin_analytics_results`를 사용한다. 모델별 집계·후보 평가 이력에 필요한 추가 테이블/API는 코드 구현 전 계약과 롤백을 계획한다.

## 6. 검증·미정 설정·승인

- 2026-12-29 단일 방송 검증에서 실제 CDC 종료 이벤트, Bronze·Silver·Gold YARN 실행, JDBC 멱등 upsert와 브랜치 API DB 조회를 확인했다. production Admin API route는 `404`라 운영 API·UI E2E는 검증하지 못했다. 삭제 CDC, TTL, 재시작 checkpoint, 사람 라벨·모델 검증은 남아 있다.
- 미정값은 유예시간, 스케줄 간격, `CHAT_RAW_TTL_DAYS`, 약한 라벨 기준, 사람 검수 기준량·표본 방식, 승인 지표 하한, refund 정책이다. 환경 설정·정책 테이블로 바꿀 수 있도록 구현하고 기본값은 회의 합의 전 운영에 적용하지 않는다.
- 실제 connector 변경은 `studio_sessions` include 및 route 추가다. 원복할 때 두 항목을 빼고 connector 상태를 확인한다. 운영 HDFS ACL·DB 최소 권한, 원문 보존·삭제와 Jenkins 작업은 별도 확정한다.
- 롤백: Bronze 앱을 중지하고 Jenkins 재제출 작업을 비활성화한다. connector 변경은 `studio_sessions` include 및 route를 제거한다. 분석 결과와 테스트 HDFS 경로는 별도 정리 전까지 유지하며 자동 삭제하지 않는다.
- 호환성: 기존 `admin_analytics_results` unique key `(metric_date, broadcast_key)`와 Admin 조회 컬럼을 유지한다. Spark는 그 테이블에 필요한 결과만 upsert하고 API 응답 계약·Admin DB 스키마 변경은 추가하지 않는다.
