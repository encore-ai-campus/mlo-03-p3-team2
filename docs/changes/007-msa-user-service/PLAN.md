# MSA 전환 2차 · User API 정리 및 DB 분리 — PLAN

- 위험도: R3 | 담당: 전희정 | 상태: 작업자 승인 · 운영 전환 별도
- 목적: User는 회원·카탈로그·상품·장바구니·주문의 원본만 운영한다. Live·Video·Admin이 소유한 기능은 각 서비스 API에서 제공한다.
- 전환 조건: [004 Video](../004-msa-video-service/REVIEW.md), [005 Live](../005-msa-live-service/REVIEW.md), [006 Admin](../006-msa-admin-service/REVIEW.md)의 실제 라우팅·쓰기 인계와 소비자 전환을 확인한다. 격리 환경의 스키마·API 구현과 테스트는 승인 후 먼저 진행할 수 있다.

## User API · 의존성 정리
- 유지: 가입·로그인·내 정보, 카테고리·인기 검색어·채널·팔로우, 상품 목록·검색·상세, 장바구니·주문. 상품 원본 쓰기는 승인된 User 내부 수집 경로를 제공하고 공개 상품 쓰기 권한 변경은 별도 계약으로 다룬다.
- 이관: 방송·좋아요·채팅·스튜디오를 Live로 넘긴다. 특히 HAProxy에서 User로 보내는 `/api/live/broadcasts/search`와 기존 `/api/broadcasts*`·`/api/studio/*` 호출자를 확인하고, 화면 응답 형태와 기존 URL 전환 검증 후 User 라우터를 정리한다.
- 상품 목록·검색·상세의 `broadcast_key`, `broadcast_title`, `related_products`는 User 로컬 조회본에서 유지한다. 장바구니의 방송 ID는 Live 조회본에서 검증하고, 주문 확정은 저장된 방송 ID·상품 스냅샷과 User 원본 가격·재고를 사용한다.
- Admin 목록의 원본 조회는 상품·주문을 User, 방송을 Live에서 받도록 별도 서비스 계약을 확정한 뒤 전환한다. 기존 Admin Kafka 대시보드의 토픽과 집계 정의를 유지한다.

## DB · CDC 계약
- `enshora_user` 원본 10개: `users`, `categories`, `channels`, `channel_follows`, `products`, `popular_keywords`, `carts`, `cart_items`, `orders`, `order_items`. 독립 DDL을 적용해 빈 DB로 시작한다. 기존 `enshora`·v1 데이터(회원·상품·장바구니·주문·주문상품 등)와 PK(`products.id`, `orders.id` 포함), AUTO_INCREMENT 값은 이관·보존하지 않는다. [#122](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/122) 초기 데이터 기준에 맞춘 작업자 결정(2026-12-28)이다. 기존 DB는 보관하고 수정·삭제하지 않는다.
- 배포된 User 서비스의 DB 연결·권한은 `enshora_user`로 제한한다. 개발 통합 검증도 독립 테스트 DB에서 진행한다. 공용 `enshora`에 연결하는 중간 배포나 자동 폴백은 사용하지 않는다.
- 방송 원본 6개는 Live 소유로 유지한다. `cart_items.source_broadcast_id`·`order_items.source_broadcast_id`는 새 주문·장바구니에서 현재 Live의 숫자 ID를 논리 참조하고 서비스 간 FK를 제거한다. 과거 장바구니·주문 행은 가져오지 않는다. User 내부 FK와 가격·재고 트랜잭션은 유지한다.
- `broadcast_catalog`·`broadcast_product_catalog`은 방송과 연결의 읽기 전용 복사본이다. Live CDC의 방송과 연결 이벤트를 기존 토픽에서 받아, 연결은 Kafka 키인 방송 ID와 별개로 행 ID로 식별한다. 삭제·재처리를 처리하고 DB 저장 후 오프셋을 커밋한다.
- 새 DB의 초기 기준정보(채널·카테고리)는 별도 등록하며 이미 새 DB에서 만든 기준정보는 재사용한다. 개발용 데모 시드는 격리 테스트에 사용한다. 공용 DB 이관·시퀀스 대조 SQL과 해당 회귀 테스트를 제거한다. Live 조회본 초기 적재가 필요한 경우 [초기 적재 SQL](../../../backend/user/sql/005_bootstrap_live_catalog.sql)로 새 Live 원본과 초기 CDC 위치를 맞춘다. Video 조회본은 User API에서 실제로 필요한 계약이 확인되는 경우 추가한다.
- 상품·주문·주문상품 CDC 발행을 `enshora_user`로 옮긴다. 기존 키·스키마를 유지하고 새 DB 쓰기 전에 기존 발행 범위와 신규 소스가 겹치지 않도록 확인한다. 전용 DB는 이관 없이 시작하고, 토픽과 소비자 저장소는 이전 이벤트가 남아 있는지 별도로 확인한다.
- 크롤러는 [008 개정 계약](../008-crawler-user-api/PLAN.md)에 따라 User 상품 API와 Live 방송 연결 API를 사용한다. 일반 적재 및 이미지 조회·갱신에 DB 접속이 필요 없어야 한다.

## 구현 · 인수 조건 · 복구
1. 현재 경로와 소비자를 대조하고 격리 MariaDB 10.11에서 User 전용 DDL의 빈 초기 상태, 신규 PK 자동 발급·FK·주문 스냅샷을 검증한다. 운영 전환 전에는 신규 DB에 기존 회원·상품·장바구니·주문 데이터가 유입되지 않았는지 확인한다. 기존 데이터나 시퀀스 대조·이관은 하지 않는다.
2. User 상품 API는 처음부터 `enshora_user`를 사용한다. Live의 방송 연결 API·쓰기 인계와 Admin 조회 전환을 검증한 뒤 008 크롤러를 활성화하고, 구·신규 공개 경로를 대조한 후 User에서 이관 완료된 라우터를 제거한다.
3. 운영 전환은 별도 승인 후 진행한다. 장애 시 쓰기를 중지하고 `enshora_user`에서 검증한 호환 릴리스·백업으로 복구한다. 신규 쓰기 이후 데이터 복원이 필요하면 복구 전 변경분을 보관하고 대조한 뒤 재개한다.
- AC-01: 회원·카탈로그·상품·장바구니·주문의 공개 계약과 상품 방송 링크를 보존한다. 주문 가격·재고 검증, 스냅샷, 빈 초기 상태 및 신규 ID 자동 발급을 검증한다.
- AC-02: User 계정에 `enshora_user` 권한만 부여하고 공용 DB가 없는 환경에서 정상 기동·조회·쓰기를 검증한다. 방송·채팅·스튜디오 경로는 Live에서 동작하며 방송 연결은 Live만 쓴다.
- AC-03: 빈 DB 전환 이후 신규 상품·주문 CDC와 소비자, 크롤러의 상품 성공·연결 실패·재시도를 팀 테스트 환경에서 검증한다.
- 수정 대상: `backend/user/`, 소비자·라우팅 계약, [008](../008-crawler-user-api/PLAN.md), `SPEC.md`. Live 인계는 이세훈, Admin·화면은 이자연, DB·CDC·배포는 조경호와 맞춘다.
- 검증: `backend/`에서 Ruff 포맷·린트와 `python -m pytest user/tests -q`. 변경한 서비스·크롤러·프론트와 빈 DB 전환 전후 팀 테스트 검증 결과를 REVIEW에 남긴다.

## User 운영 전환 · 적용 승인 대기

- 완료 근거는 [REVIEW](REVIEW.md)에 있다. Live 쓰기 인계, 상품의 MongoDB·ES 반영, 주문·주문상품의 Admin 반영을 실측했다. 임시 소스는 중지했다.
- **ID 분리안**: Kafka에 새 User 토픽 `enshora.catalog.product.v2`, `enshora.commerce.order.v2`, `enshora.commerce.order-item.v2`를 마련한다. `v2`는 데이터 범위를 구분하며 기존 키(`id`, 주문상품의 `order_id`), 이벤트 형식, tombstone을 유지한다.
- 토픽 생성과 Debezium·Elasticsearch·MongoDB 설정 예시, 적용 순서는 [Kafka User 가이드](../../kafka/user.md#user-운영-전환--v2-토픽과-커넥터)에 정리했다.
- MongoDB 대상은 `enshora.products`를 유지한다. 기존 상품 문서는 작업자가 직접 삭제했다. 전환 창에는 기존 `v1` MongoDB Sink가 해당 컬렉션에 쓰지 않는 상태와 컬렉션 0건을 확인한 뒤, `enshora.catalog.product.v2`만 처음부터 소비하는 Sink를 같은 컬렉션에 연결한다. 문서가 있으면 원인을 확인하고 전환을 보류한다.
- ES 인덱스, Admin의 상품·주문·주문상품 조회본 및 커머스 집계, Live의 상품 조회본을 새 토픽 전용으로 마련한다. 새 토픽은 처음부터 소비하고, Admin의 방송·채팅·좋아요 집계와 기존 토픽의 소비 위치는 유지한다.
- Kafka `v1`, 기존 ES 인덱스·Admin 및 Live 조회본·소비 위치는 보관한다. 같은 ID의 신규 이벤트가 옛 조회본이나 집계를 변경하지 않는지 격리 환경에서 검증한다. 신규 DB의 다음 ID는 테스트로 사용한 번호 이후 실제 발급값을 따른다.
- Admin 대시보드와 별도로 상품·주문 목록의 원본을 User로 연결하고 방송 조회는 Live 경로를 유지한다. Live 연결과 User 방송 조회본의 기존 `product_id`가 신규 상품을 잘못 가리키지 않는지 확인한다. 기존 연결이 발견되면 새 데이터 범위로 구분할 방법이 마련될 때까지 전환을 보류한다.
- **1. 준비**: 배포 커밋과 `backend` 라벨을 검증한다. Jenkins `enshora-backend-env`의 `DB_HOST=192.168.0.169`, `DB_NAME=enshora_user`와 새 슬롯의 접근 권한을 확인한다. 방송 조회본과 채널·카테고리 ID를 Live와 맞춘다.
- Jenkins `Deploy` 뒤 자동 실행되는 `Switch HAProxy` 앞에 승인 단계를 마련한다. 비활성 슬롯의 실제 연결 DB와 CDC 검증이 끝날 때까지 전환을 대기하도록 한다. 파이프라인 변경은 별도 R3 승인 후 적용한다.
- **2. 쓰기 중지 및 인계점 기록**: 크롤러와 기존 User 운영 쓰기(가입·장바구니·상품·주문 등)를 일시 중지하고 진행 중인 요청을 비운다. 기존 CDC와 소비가 따라잡으면 소스 설정·binlog 위치, 토픽별 마지막 오프셋·소비 위치, 현재 HAProxy 슬롯을 기록한다.
- **3. CDC 전환**: 공유 소스에서 `enshora.products`, `enshora.orders`, `enshora.order_items`만 제외하고 Live 4개 범위는 유지한다. 기존 오프셋과 Live 발행이 유지되는지 확인한다. 전용 원본 테이블이 비었음을 재확인하고 고유 서버 ID·prefix·스키마 이력으로 `.169`의 `enshora_user` 3개 테이블을 읽는 운영 소스를 `no_data`로 시작한다.
- 새 소비자를 준비하고 전용 소스의 binlog 연결을 확인한 뒤 승인된 테스트 쓰기를 검증한다. 새 토픽의 `source.db=enshora_user`, 상품의 MongoDB·ES·Live 반영, 주문·주문상품의 Admin 반영·삭제와 소비 위치를 확인한다. `v1`에 동일 테스트 이벤트가 없는지 확인한다.
- **4. Jenkins User 배포**: 비활성 슬롯에서 `/health`, `/api/categories`, 실제 `SELECT DATABASE() = enshora_user`를 확인한다. 회원·상품 상세·장바구니·주문 경로와 Live 방송 표시를 검증한다. 임시 데이터가 있으면 정리한 뒤 다음 단계로 진행한다.
- **5. HAProxy 및 쓰기 재개**: User 슬롯과 User 소비자 조회 경로를 승인된 전환 창에 바꾼다. 외부 `/api/health`의 슬롯 색상·대표 User/Live 경로·Admin 조회를 확인한 뒤 일반 User 쓰기를 재개한다. 이세훈에게 알리고 Live 크롤러 API 배포를 확인한 뒤 크롤러를 재개한다.
- **복구**: 일반 신규 쓰기 전에는 쓰기 중지를 유지하고 새 CDC·소비를 멈춘 뒤 저장한 공유 소스 설정과 User·소비자 라우팅을 복원한다. MongoDB의 기존 Sink를 재개하기 전에는 `enshora.products`의 문서 상태와 복구 자료를 확인한다. 테스트 이벤트와 소비 위치는 보존한다. 실제 신규 쓰기가 발생한 뒤에는 양쪽 쓰기를 멈추고 새 DB와 CDC 변경분을 보존·대조한 뒤 복구 방향을 작업자와 결정한다.
- **협업**: 조경호와 토픽·Sink·배포·라우팅을, 이자연과 Admin 조회·집계 전환을, 이세훈과 Live 상품 조회본·방송 참조·크롤러 재개를 맞춘다.
