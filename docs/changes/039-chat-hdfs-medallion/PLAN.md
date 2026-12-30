# 채팅 HDFS Bronze → Silver → Gold 계획

- 위험도 R3 · 1차 작업자 승인 완료 · Spark 배치와 HDFS 저장 경로 변경

## 목표와 계약

- `enshora_live.chat_messages` → Debezium → `enshora.live.chat.v1`의 기존 CDC 계약과 Kafka 토픽 설정을 유지한다.
- `enshora_admin.admin_analytics_results`의 스키마, `(metric_date, broadcast_key)` 키, Admin API 응답과 매출 집계 방식을 유지한다.
- 관리자 `/analytics` 화면과 프론트 코드는 그대로 유지한다. KST 기간 조회, 선택적 방송 키 필터, 날짜·방송별 채팅 및 감성 표시를 기존 API 응답으로 검증한다.
- 1차는 채팅 Silver와 일별 Gold Parquet, 기존 Admin DB 적재까지 연결한다. 2차는 방송·1분 단위 감성 Gold를 HDFS에 추가한다. 모델 학습·서빙은 별도 계획으로 다룬다.

## HDFS 저장과 처리

- Bronze는 `/bronze/enshora/chat/broadcast_id=<ID>/ingest_date=<KST 수집일>/`의 기존 Parquet과 `bronze-chat-v1` 체크포인트를 사용한다. 사용자 ID와 Kafka 원문 전체는 추가 저장하지 않는다.
- Silver는 `/silver/enshora/chat/broadcast_id=<ID>/`에 방송별 최신 채팅을 Parquet으로 저장한다. 기존 방송·스튜디오 세션 Silver로 처리할 방송을 선택한다.
- Silver는 메시지 ID별 최신 CDC를 선택하고 삭제 이벤트를 반영한다. 발송 시각을 파싱하고 공백을 정리하며 전화번호를 마스킹한다. 이모지·반복 문자·부정 표현은 보존한다.
- Silver는 집계 가능 여부와 감성 분석 대상 여부를 따로 기록한다. 기존 채팅 건수는 유효한 ID와 발송 시각을 기준으로 유지하고, 본문 검사를 통과한 채팅에만 감성 분석을 적용한다. 유효하지 않은 행은 사유별 건수로 기록한다.
- 일별 Gold는 `/gold/enshora/chat-daily/metric_date=<KST 발송일>/broadcast_id=<ID>/`에 저장한다. 채팅 수와 선택적 KNU 감성 건수를 기록하고, 기존 판매 집계와 결합해 Admin DB에 upsert한다. 사전이 없으면 기존 감성 컬럼의 처리 방식을 유지한다.
- 2차 Gold 경로는 `/gold/enshora/chat-sentiment-minute/event_date=<KST 발송일>/broadcast_id=<ID>/`로 잡는다. 1분은 메시지 발송 시각의 집계 구간이다. 결과는 HDFS에서만 사용하며 기존 관리자 화면은 날짜·방송 단위를 유지한다. 첫 구현은 종료 후 배치다.

## 실행·재처리·보존

- 기존 `gold-batch`에서 일반 Silver 갱신 → 채팅 Silver → 일별 Gold Parquet 공개 → Admin DB upsert 순서로 실행한다. `END_GRACE_MINUTES`와 `REPROCESS_DAYS`를 유지한다.
- 최근 종료 방송의 보존된 Bronze를 방송별로 다시 읽어 지연·중복·삭제 CDC를 반영한다. 삭제로 기존 집계일의 마지막 채팅이 사라지면 해당 일자의 채팅 건수를 0으로 갱신한다. 수집 누락·TTL 만료는 0으로 덮어쓰지 않는다.
- HDFS 출력은 임시 경로에서 완성한 뒤 공개한다. 같은 방송·날짜 재실행은 중복 없이 교체하고, HDFS 공개 후 DB 적재가 실패하면 동일한 Gold 결과로 재시도한다.
- 최신 `main`에서 다시보기 삭제 연동과 TTL 정리 잡이 보류된 상태를 유지한다. 채팅 Silver 접근을 제한하고, 원문 정리 정책을 재개할 때 Silver도 함께 적용한다. 숫자만 있는 Gold는 기존 집계 보존 정책을 따른다.
- 기존 Bronze 파일은 재처리 입력으로 활용한다. 승인 후 필요한 HDFS 환경 변수와 경로 권한·운영 절차를 `.env.example`과 실행 문서에 반영한다.

## 검증과 원복

- 격리된 HDFS와 검증용 DB에서 같은 방송의 기존·신규 집계와 매출 결과를 비교한다. 중복·수정·삭제, 자정 경계, 무채팅/누락 구분, 사전 미설정, 재실행과 DB 실패 후 재시도를 확인한다.
- YARN의 격리 경로에서 한 방송을 처리해 세 계층의 Parquet과 Admin DB 적재 입력을 대조한다.
- 원복은 배치의 채팅 입력을 기존 Bronze 경로로 되돌리고 기존 DB upsert를 재개한다. 신규 Silver·Gold 출력은 원복 시 보존하고 검증에 사용한다.
- 구현 전 현재 작업자 승인을 받는다. HDFS 경로와 정리 작업 변경은 인프라 담당과 공유하고, 구현 후 `REVIEW.md`에 검증 결과와 남은 항목을 기록한다.
