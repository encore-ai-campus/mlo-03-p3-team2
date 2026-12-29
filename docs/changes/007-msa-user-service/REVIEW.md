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

## 상품 CDC 실측 · 작업자 승인

- MariaDB `.169`의 `enshora_user.products`에 테스트 상품 한 건(ID 1)을 생성하고 가격을 1,234에서 2,345로 변경한 뒤 삭제했다. 테스트 전 기존 MariaDB·Kafka·MongoDB·ES·Admin·Live에서 키 충돌 여부를 확인했다.
- 상품 토픽 파티션 0의 오프셋 13~16에서 생성·수정·삭제·tombstone을 확인했다. 자동 확인의 tombstone 대기는 시간 초과됐고, 별도 오프셋 조회로 tombstone을 직접 확인했다.
- MongoDB `enshora.products`와 Elasticsearch `enshora.catalog.product.v1`에서 생성·가격 변경을 확인했다. 최종 조회에서 MariaDB·MongoDB에 테스트 상품이 없었고 ES 문서 조회는 404였다. Admin에 테스트 상품 행은 없었으며 Live에는 `is_deleted=1`인 삭제 표시가 남았다.
- 임시 소스 `enshora-user-product-cdc-smoke-1222f6a4f2`의 `STOPPED` 상태를 확인했다. 기존 커넥터 5개 설정과 User HAProxy `blue` 라우팅은 유지됐다. 상품 CDC 경로만 실측했으며 주문·주문상품 및 운영 전환 검증은 별도다.

## 주문·주문상품 CDC 실측 · 작업자 승인

- 상품 토픽을 발행하지 않는 임시 소스로 `.169`의 `enshora_user.orders`와 `order_items`만 캡처했다. 기존 MariaDB·Kafka·Admin 키를 대조해 주문과 주문상품에 각각 ID 4를 사용했다. 테스트 주문의 금액은 1,200 → 2,400, 주문상품 수량은 1 → 2로 변경했으며 주문 상태는 `pending`을 유지했다.
- 두 Kafka 토픽에서 생성·수정·삭제·tombstone을 확인했다. 주문은 파티션 0 오프셋 2~5, 주문상품은 파티션 0 오프셋 3~6이다. 주문 키는 `id`, 주문상품 키는 `order_id`였다.
- Admin 투영에는 테스트 주문·주문상품 행과 해당 토픽의 커밋 오프셋이 없었다. 테스트 전부터 양쪽 Admin 워커가 기존 좋아요 이벤트의 숫자형 `updated_at`을 MariaDB `DATETIME`에 저장하다 오류 1292로 재시작했다. 운영 Admin 서비스와 소비 위치는 수정하지 않았다.
- 테스트 주문·주문상품 및 외래 키에 사용한 비활성 테스트 회원·상품을 삭제하고 MariaDB 잔존 건수 0을 확인했다. Kafka에는 테스트 이벤트와 tombstone이 남는다. 임시 소스 `enshora-user-order-cdc-smoke-14c97334d5`는 `STOPPED`, 기존 커넥터 5개는 `RUNNING`, User HAProxy는 `blue`로 유지됐다.

## Admin 수정 배포 후 주문 CDC 재검증 · 작업자 승인

- Blue·Green의 운영 Admin worker 파일이 PR #168(`856f5e9`)과 일치했다. 두 슬롯의 헬스체크는 200이고 테스트 전후 worker PID·재시작 횟수가 동일했다. 현재 프로세스 시작 이후 오류 1292는 없었고 소비 그룹은 2개 멤버로 `Stable`이었다.
- `.169`의 `enshora_user`에 주문·주문상품 ID 6을 생성했다. Kafka에서 원본 DB `enshora_user`와 생성·수정·삭제·tombstone을 확인했다. 주문은 파티션 1 오프셋 1~4, 주문상품은 파티션 0 오프셋 7~10이다.
- Admin 조회본에서 주문 금액 1,200 → 2,400과 수량 1 → 2를 확인했다. 삭제 후 두 조회본에 삭제 표시가 남았고 전체 주문 수는 3 → 4 → 3으로 복귀했다. 테스트 주문 상태는 `pending`이었다. Admin 처리 위치와 Kafka 커밋을 확인했고 두 테스트 파티션의 최종 lag는 0이었다.
- 임시 소스의 초기 오프셋이 비어 준비 확인이 한 차례 시간 초과됐다. 소스를 중지한 뒤 재개하고 MariaDB binlog 연결을 확인한 다음 테스트 데이터를 생성했다.
- 테스트 주문·주문상품과 보조 회원·상품은 원본 DB에서 모두 삭제했다. 임시 소스 `enshora-user-cdc-retake-89a2f37e75-source`는 `STOPPED`이며 기존 커넥터 설정·상태와 HAProxy User·Admin `blue` 라우팅을 유지했다.

## 상품 검색 CDC v1·v2 격리 검증

- 로컬 임시 MariaDB 10.11의 `enshora`와 `enshora_user`에 각각 저장소의 스키마를 적용하고 동일 상품 ID `413`을 사용했다. Debezium의 원본 DB별 라우팅과 기존 Elasticsearch Sink의 키 추출 설정을 복제한 임시 커넥터로 테스트 토픽과 인덱스 `enshora-test-catalog-isolation-54c50a84.v1`·`.v2`를 연결했다.
- `enshora` 상품은 900원으로 생성했다. `enshora_user` 상품의 생성(1,200원)·수정(2,400원)·삭제(문서 조회 404)와 Kafka tombstone을 확인했다. `v2`에서는 파티션 0 오프셋 0~3, `v1`에서는 기존 상품 생성 1건만 확인했다.
- 모든 단계에서 `v1` 문서의 가격 900원, 본문, Elasticsearch `_version`·`_seq_no`가 동일했다. 운영 커넥터 설정·상태와 운영 상품 인덱스의 문서 지문도 전후 동일했다. 임시 커넥터·토픽·인덱스는 삭제했다.

## 운영용 v2 설정 준비 · 미적용

- 상품·주문·주문상품 토픽 생성 옵션과 `enshora_user` Debezium 소스, 새 Elasticsearch 인덱스와 기존 MongoDB `enshora.products`를 대상으로 하는 상품 Sink 예시를 준비했다. [Kafka User 가이드](../../kafka/user.md#user-운영-전환--v2-토픽과-커넥터)에 적용 조건을 기록했다.
- `bash -n`, Kafka Connect JSON의 필터·라우팅·키·대상 대조, Ruff 포맷·린트, User 테스트 18개, `git diff --check`를 통과했다. 토픽 생성 스크립트 실행, 운영 커넥터 등록, 배포는 보류했다.

## 운영 v2 CDC 등록 및 검증 · 작업자 승인

- Kafka에 상품·주문·주문상품 `v2` 토픽을 파티션 2·2·1, RF 1로 만들고 보관 정책을 확인했다. `.169`의 세 원본 테이블 0건을 확인한 뒤 User 소스 `enshora-user-mariadb-source`(서버 ID `184061`)를 `no_data`로 시작했다. `v2` Elasticsearch 인덱스와 Sink를 만들고 binlog 연결·소비 그룹 할당을 확인했다.
- 작업자가 기존 쓰기·크롤러 중지를 확인한 뒤 기존 MongoDB `v1` Sink를 `STOPPED`로 바꾸고 `enshora.products`가 0건일 때 `v2` Sink를 시작했다. 공유 MariaDB 소스 설정과 기존 Elasticsearch Sink는 유지했다.
- `.169`의 `enshora_user`에 테스트 상품 ID `999906`, 주문·주문상품 ID `8`을 생성했다. 상품 가격과 주문 금액은 `1,200 → 2,400`, 주문상품 수량은 `1 → 2`로 수정했다. Kafka에서 `source.db=enshora_user`, 각 토픽의 생성·수정·삭제·tombstone을 검증했다. 오프셋은 상품과 주문이 파티션 0의 0~3, 주문상품은 파티션 0의 3~6이다.
- MongoDB `enshora.products`와 Elasticsearch `enshora.catalog.product.v2`에서 상품 생성·가격 수정·삭제를 확인했다. 두 Sink의 테스트 파티션 lag는 0이고 `v1` 상품·주문·주문상품 오프셋은 테스트 동안 동일했다. 원본 테스트 상품·주문·주문상품·회원과 테스트 검색 문서는 모두 정리했다.
- 첫 시도는 MongoDB 조회에서 정수 ID를 Decimal로 넘겨 중단했다. 테스트 데이터를 삭제하고 MongoDB를 기존 `v1` Sink로 되돌린 뒤, 정수 ID로 다시 검증해 `v2` 전환을 완료했다. Kafka에는 두 시도의 테스트 이벤트와 tombstone이 남는다.
- Admin 그룹은 여전히 주문·주문상품 `v1`을 구독한다. Admin·Live 소비자 및 검색 조회 경로 변경, 공유 소스에서 기존 세 테이블 제외, Jenkins User 배포와 HAProxy 전환은 후속 작업이다. 별도 User 브랜치에서 `bash -n`, Ruff 포맷·린트, User 테스트 18개를 다시 통과했다.
