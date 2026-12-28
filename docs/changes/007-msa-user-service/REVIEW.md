# User 전용 DB 분리 — REVIEW

- 관련 계획 [007 PLAN](PLAN.md) · 크롤러 연동 [008 REVIEW](../008-crawler-user-api/REVIEW.md)
- 상태 · 운영 전용 스키마 생성 완료 · 서비스 전환 대기

## 구현

- `enshora_user`에 User 원본 10개와 Live 방송·상품 연결 조회본 2개를 정의했다. User MariaDB 설정은 `enshora_user`만 허용한다. 공유 DB 스키마는 타 서비스의 기존 호환 테스트에서 사용한다.
- User에서 방송·채팅·스튜디오 라우터를 제거했다. Live가 기존 방송·스튜디오 경로를 함께 제공하며 기존 방송 목록의 배열 응답도 유지한다.
- 상품 조회는 User의 로컬 방송 조회본을 사용한다. 장바구니 방송 ID는 조회본에서 검증하고 주문은 User 원본의 최신 가격·재고를 확인한다. 재고 부족 시 주문을 만들지 않고 장바구니를 유지한다.
- 초기 Live 조회본 적재 SQL과 기존 상품·주문 토픽을 유지하는 User Debezium 커넥터 예시를 추가했다. 조회본 워커는 연결 행 ID로 적용·삭제하고 DB 커밋 뒤 Kafka 오프셋을 커밋한다.

## 검증 결과

- `backend/`의 Ruff 포맷 검사·린트 통과. User 17개, Live 22개, Admin 14개 테스트 통과.
- 단위 테스트에서 전용 DB 설정 제한, 기존 엔드포인트 호환, 가격·재고 검증, Live 연결 이벤트 재처리와 삭제를 확인했다. 이전 이관 경로의 격리 SQLite 테스트에서는 원본 10개 테이블의 행·ID와 주문 스냅샷 보존을 확인했다.
- 격리 MariaDB 11.4.8에 `enshora_user`와 `enshora_live`만 생성했다. 각각 자기 DB 권한만 가진 계정으로 상품 저장·방송 연결·상품 조회·이미지 갱신을 확인했다. 방송 연결 이벤트는 테스트에서 재생했다.
- AC-01·AC-02는 격리 환경에서 확인했다. AC-03의 팀 MariaDB 10.11, 실제 Debezium/Kafka 발행·구독, Admin 및 검색 소비자 전환은 대기 중이다.

## 운영 전환 전 확인

- 2026-12-28 작업자 요청에 따라 `db-01`의 MariaDB 10.11.14에서 `enshora_user`가 없는 것을 확인했다. 커밋 `fd13bb9`의 전용 DDL을 적용하고 테이블 12개, FK 9개, 총 행 수 0건을 확인했다.
- 공용 `enshora`의 데이터를 이관하지 않는다. 전용 DB 쓰기 전 기존 CDC 발행 범위와 신규 발행 범위를 일원화한다.
- 조회본 초기 적재·권한 설정·서비스 배포는 대기 중이다. Live 쓰기 인계·HAProxy 라우팅·Admin 목록의 원본 조회 전환을 팀 테스트 환경에서 확인한다.

## 팀 환경 확인 · 2026-12-28 · PR #158

- Kafka Connect에서 공용 `enshora` 소스, `enshora_live` 소스, 상품 MongoDB·Elasticsearch Sink의 커넥터와 태스크가 RUNNING 상태임을 확인했다. 팀 브로커의 상품·주문·주문 상품·방송·방송 상품 토픽과 파티션도 읽기 전용으로 조회했다.
- `enshora_user` 소스는 등록되어 있지 않았다. 테스트 DB `testdb-01`의 SSH·MariaDB 접속은 시간 초과였다. 전용 DB의 새 커밋이 Kafka와 User·Live 조회본, Admin, MongoDB·Elasticsearch에 반영되는 AC-03은 미검증이다.
- 팀 DB·토픽·커넥터에 테스트 데이터를 쓰지 않았다. 크롤러 재확인 결과와 격리 데이터 정리는 [008 REVIEW](../008-crawler-user-api/REVIEW.md)에 기록했다.

## 공용 DB 이관 경로 제거

- 공용 `enshora` 데이터는 이관하지 않기로 결정해 기존 User 이관 SQL과 시퀀스 대조 SQL, 이관 회귀 테스트를 제거했다. Live 방송 조회본 초기 적재 SQL은 [005_bootstrap_live_catalog.sql](../../../backend/user/sql/005_bootstrap_live_catalog.sql)로 번호를 바꿨다.
- 백엔드·크롤러 Ruff 포맷 검사와 린트, User 18개·Live 23개·Admin 14개·크롤러 31개 테스트, `git diff --check` 통과. 이름을 바꾼 SQL의 내용이 기존 파일과 동일하고 Kafka 가이드가 새 경로를 가리키는 것을 확인했다. 운영 DB에는 SQL을 실행하지 않았다.
