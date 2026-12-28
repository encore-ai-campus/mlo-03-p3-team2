# Enshora 서비스별 RDB 설계

MariaDB 서버 한 대에 논리 데이터베이스 네 개를 둔다. 각 FastAPI는 자기 데이터베이스
계정으로 접속한다. 12월 24일 회의의 API 분리 방향과 `main`(`ff5f9a6`, PR #100)을
기준으로, 구현된 화면과 API를 유지하는 데 필요한 테이블만 정의한다.
[회의록](../meetings/2026-12-24.md) · [DB 생성 SQL 사용 범위](../scripts/db/README.md)

DB와 테이블 생성 SQL만 있던 상태에서 네 API의 접속 설정, 서비스별 조회·쓰기 경로,
기존 데이터 이관 SQL, 방송 이벤트 조회본 갱신 방향을 정리했다. 현재 `v2` 기본 스키마는
[backend/user/sql/001_schema.sql](../backend/user/sql/001_schema.sql)(단일 `enshora` DB)이며,
향후 동일 MariaDB 서버(`192.168.0.169`) 내에서 아래 4개 논리 DB로 분리해 적용한다.

## 1. 서비스별 소유권

| API | 데이터베이스 | 원본 테이블 | 담당 기능 |
| --- | --- | --- | --- |
| 관리자 | `enshora_admin` | `admin_accounts` | 관리자 회원가입, 로그인, 계정·권한 확인 |
| 실시간 영상(서버 3) | `enshora_live` | `live_broadcasts` | 방송 생성, 송출 중 목록과 방송 상태 |
| 다시보기·쇼츠 | `enshora_video` | `live_videos`, `short_videos` | 다시보기·쇼츠의 제목, 공개 상태, 재생 URL 등 |
| 기존 서비스 | `enshora_user` | `users`, `live_products` | 일반 회원가입·로그인, 상품 목록·검색·상세, 현재 상품 등록·수정 |

기존 서비스는 방송 검색과 상품 상세를 위해 같은 DB에 조회용 테이블 `broadcast_catalog`,
`video_search_items`를 둔다. 방송 제목은 실시간 영상 서비스가 관리하고, 재생 가능한
다시보기 메타데이터는 다시보기·쇼츠 서비스가 관리한다. 관리자의 상품·영상 조작 화면은
해당 원본을 소유한 서비스의 API를 호출한다. 대시보드에서 볼 영상 정보도 소유 서비스가 제공한다.
영상 서비스에도 다시보기 응답용 `broadcast_catalog`를 둔다.

기존 코드는 관리자 인증과 회원 인증이 같은 `users` 테이블을 읽고, 실시간 방송 상태를 메모리에
보관했으며, 다시보기 API가 `live_broadcasts`에 조인했다. 새 진입점은 이 경로들을 서비스별 DB와
같은 DB 안의 조회본으로 바꾼다. 임시 쇼츠 manifest 라우트는 기존 합본 앱의 호환 기능으로 남는다.
팀 테스트 DB의 실제 스키마 대조 결과는 4절에 정리한다.

## 2. 테이블 구조

모든 테이블에 `id` PK, `created_at`, `updated_at`을 둔다. 새로 기록하는 시각은 UTC 기준이다.
회원 ID는 기존 `BIGINT`를, 상품 ID는 기존 `INT`를 유지한다. 방송 ID는 기존
`BIGINT UNSIGNED`를 유지하며, 같은 ID를 복사하거나 참조하는 컬럼도 타입을 맞춘다.

| DB · 테이블 | 주요 컬럼 | 제약·인덱스 |
| --- | --- | --- |
| `enshora_admin.admin_accounts` | `id`, `login_id`, `email`, `password_hash`, `role`, `is_active` | `login_id`, `email` 각각 UNIQUE. `role = 'admin'` |
| `enshora_live.live_broadcasts` | `id`, `broadcast_key`, `title`, `status`, `scheduled_at`, `started_at`, `ended_at` | `broadcast_key` UNIQUE. 송출 중 목록에 `(status, started_at, id)` 인덱스. 상태는 `pending`, `live`, `ended` |
| `enshora_video.live_videos` | `id`, `broadcast_id`, `playback_type`, `title`, `status`, `playback_ref`, `thumbnail_url`, `published_at`, `duration_ms` | 기존 ID 보존. 이관 범위는 `replay`, `recorded`. `broadcast_id`는 같은 DB의 `broadcast_catalog.id`를 참조 |
| `enshora_video.short_videos` | `id`, `short_key`, `video_url`, `thumbnail_url`, `title`, `description`, `category`, `channel_name`, `duration_sec`, `views`, `likes`, `tags_json`, `notice`, 상품 표시 필드, `status`, `published_at` | 테스트 DB의 컬럼과 인덱스 유지. `short_key` UNIQUE. `(status, published_at)`, `(category, status)` 인덱스 |
| `enshora_video.broadcast_catalog` | `id`(원본 방송 ID), `broadcast_key`, `title` | `broadcast_key` UNIQUE. 다시보기 응답의 방송 키·제목 제공 |
| `enshora_user.users` | `id`, `login_id`, `email`, `password_hash`, `role`, `is_active` | `login_id`, `email` 각각 UNIQUE. `role = 'user'` |
| `enshora_user.live_products` | `id`, `product_key`, `broadcast_id`, `name`, `price`, `description`, `image_url` | 기존 `product_key` UNIQUE 유지. `broadcast_id`는 같은 DB의 `broadcast_catalog.id`를 참조. 같은 방송의 관련 상품 조회에 `(broadcast_id, id)` 인덱스 |
| `enshora_user.broadcast_catalog` | `id`(원본 방송 ID), `broadcast_key`, `title` | `broadcast_key` UNIQUE. 기존 상세와 검색 응답은 여기에 있는 방송 키·제목 사용 |
| `enshora_user.video_search_items` | `id`(검색 응답의 영상 ID), `source_type`, `source_id`, `broadcast_id`, `title`, `playback_type` | `(source_type, source_id)` UNIQUE. `broadcast_id`는 `broadcast_catalog.id`를 참조. 기존 검색 범위에 맞춰 라이브와 다시보기만 적재 |

- `admin_accounts`와 `users`에는 기존 `users`에서 역할별 행을 옮긴다. ID와 비밀번호 해시를
  보존한다. 분리 후 로그인 ID·이메일의 유일성 범위는 각 DB다. 계정 참조에는 역할과 ID를
  함께 사용하고, 관리자 API는 관리자 역할을, 일반 회원 인증 API는 일반 사용자 역할을 검증한다.
  실시간 채팅은 서명된 JWT를 확인해 사용자 DB 직접 조회를 피한다.
- 실시간 송출 연결, 시청자 수, 송출 키는 현재 시그널링의 실행 상태로 다룬다. RDB는 방송의
  영속 ID와 상태·시각을 관리한다. 기존 `live_broadcasts.id`를 먼저 이관하고, 송출 앱이 DB에서
  새 ID를 발급받도록 바꾼다. 메모리 방송 ID는 재시작 시 재사용되므로 기존 DB ID와 자동으로
  동일시하지 않는다. 새 채번은 현재 목업이 예약한 `101~499`도 건너뛴다.
- 다시보기 `live_videos.playback_ref`와 `short_videos.video_url`은 기존 재생 주소를 유지한다.
  임시 쇼츠 manifest에서 이관할 항목은 고정된 `short_key`로 매핑하고, 정적 영상 API가 이미
  사용하는 `short_videos.id`는 보존한다.
- `video_search_items.id`의 기존 값은 유지한다. 새 행의 ID는 기존 서비스 DB에서 발급하고,
  원본은 `(source_type, source_id)`로 찾는다. 이관한 라이브 검색 행은 `legacy_live_video`와
  기존 `live_videos.id`, 새 라이브 검색 행은 `live_broadcast`와 원본 방송 ID를 쓴다.
  다시보기는 `replay`와 영상 DB의 `live_videos.id`로 연결한다.
- 상품평, 주문·결제, 재고 관리, 냉장고·레시피, 채팅 기록은 이번 RDB 분리 범위에서 제외한다.
  기존 단일 DB의 관련 테이블과 제약은 이관 및 전환이 끝날 때까지 보존한다.

## 3. 서비스 간 연결과 초기 이관

1. 승인된 새 환경에 `scripts/db/001_create_service_databases.sql`로 DB와 테이블을 만든다.
   초기 스키마는 SQL 파일로 관리한다. 서비스별 접속 계정에는 해당 DB의 필요한 권한만 별도로 부여한다.
2. 기존 `users`를 역할별로 옮기고, `live_broadcasts`에서 실시간 DB의 원본과 기존·영상 서비스의
   방송 조회본을 만든다. 기존 `live_products`는 ID를 유지해 옮긴다. 방송 키는 `broadcast_catalog`에서
   읽어 기존 API 응답 필드인 `broadcast_key`, `broadcast_title`을 채운다.
3. 기존 `live_videos`에서 `replay`, `recorded` 행을 옮기고 `short_videos`를 영상 DB로 옮긴다.
   manifest에만 있는 쇼츠는 별도로 키를 매핑한다. 기존 방송 검색에 쓰이는 `live`, `replay` 행은
   기존 서비스의 검색 테이블에 옮긴다.
   앱 전환 후 일반 로그인·관리자 로그인, 상품 검색→상세→관련 상품, 방송 목록과 다시보기·쇼츠
   응답을 각각 비교한다.
4. live API는 방송 DB 커밋 뒤 Kafka 이벤트를 발행한다. user/video 서비스 소비기는 자기 DB의
   방송 조회본을 갱신하고, user 서비스는 검색 조회본도 갱신한다. Outbox 없이 발행하므로 Kafka
   실패 시 원본 DB와 조회본이 달라질 수 있다. 전환 시 lag와 행 수를 확인하고 누락을 재적재한다.

서로 다른 DB는 ID로 연결한다. DB 간 FK나 SQL JOIN 대신, 각 서비스가 자기 DB에 필요한 조회본을
관리한다. 이후 Elasticsearch로 검색을 옮길 때는 상품·방송 검색에 필요한 필드만 색인하고,
MongoDB 상품 상세는 현재 상품 ID를 사용해 조립한다. 상세에서 함께 읽는 기본 정보·이미지·방송
요약은 임베딩하고, 상품평 기능이 추가될 때 상품평 본문은 `product_id`로 연결한 별도 문서로 관리한다.

## 4. 팀 테스트 DB 대조 항목

`testdb-01`의 `enshora`(MariaDB 10.11.14)를 읽기 전용으로 조회했다. 기본 테이블은
`users`, `live_products`, `live_broadcasts`, `live_videos`, `short_videos`, `chat_messages`
총 6개다. `alembic_version` 테이블은 조회되지 않았으므로, `short_videos`가 있어도 어떤
마이그레이션을 실제로 적용했는지는 확인할 수 없다. 새 DB의 기준 정의는 `scripts/db/`의 SQL로 관리한다.

| 현재 기능 | 코드에서 확인한 테이블 | 실제 테스트 DB 대조 결과 |
| --- | --- | --- |
| 일반·관리자 로그인, 회원가입 | `users` | 필요 컬럼 존재. 로그인 ID·이메일 고유키와 `user`·`admin` 역할 제약 확인 |
| 상품 목록·검색·상세 | `live_products`, 상세 조인에 `live_broadcasts` | 필요 컬럼 존재. 상품 ID는 `INT`, 방송 ID는 `BIGINT UNSIGNED`. 상품 키 고유키와 방송 FK 확인 |
| 방송 제목 검색 | `live_videos`, `live_broadcasts`, `live_products` | 영상 이름·방송 제목·상품명 컬럼, 영상의 방송 FK, `live`·`recorded`·`replay` 제약 확인 |
| 다시보기 | `live_videos`, `live_broadcasts` | 재생 주소, 썸네일, 공개 시각, 영상 길이 등 조회 컬럼 존재 |
| 쇼츠 | `short_videos` | 조회 컬럼과 `short_key` 고유키, `(status, published_at)`, `(category, status)` 인덱스 확인 |
| 실시간 방송 목록·송출 | 실행 중 앱 메모리 | `live_broadcasts`는 있지만 `status` 컬럼은 없다. 방송 상태 영속화는 분리 작업에서 추가 |
| 실시간 채팅 | 인증 조회는 `users`, 메시지 송수신은 메모리 | `chat_messages.video_id`의 `live_videos.id` FK는 있으나 현재 채팅 코드에는 저장 쿼리가 없다. 이번 분리에서는 기존 테이블을 보존하고 이관을 보류한다 |

현재 상품 상세와 상세 JOIN 부하 시험은 쿼리가 다르다. 부하 시험용 `products`,
`broadcast_products`, `product_options` 등은 이 테스트 DB에 없다. 동일 DB로 부하 시험용
API를 띄우면 해당 쿼리에 필요한 테이블을 찾을 수 없다. 이번 대조는 스키마 메타데이터와
소스 코드 기준이며, 사용자 데이터와 API 응답은 조회하지 않았다.

## 5. 관리자 상품 등록 화면의 v2 DB 모델

아래 현재 모델은 [v2 DDL](../backend/user/sql/001_schema.sql) 기준이다. 앞 절의 `live_products`는 과거 이관 설계와 팀 테스트 DB 대조에 해당한다. 이번 화면의 기준은 v2의 `products`와 `broadcast_products`다.

| v2 테이블 | 현재 구조 | 관리자 등록 반영안 |
| --- | --- | --- |
| `channels` | `id`로 `products.channel_id`가 참조 | 관리자 선택 목록으로 채널 ID와 이름 제공 |
| `products` | `id`, 고유 `product_key`, `channel_id`, `name`, `image_url`, `list_price`, `discount_rate`, `stock_qty`, `is_free_shipping`. 설명 컬럼 없음 | 선택 컬럼 `description` 추가 제안. 기존 행의 값은 `NULL` 허용. 최대 길이는 API 계약에서 확정하고 기존 상품 키와 ID 보존 |
| `broadcasts` | 숫자 `id`와 주소에 쓰는 `route_key` | 화면이 보낸 방송 키를 서버에서 숫자 ID로 해석하고 라이브 상태 확인 |
| `broadcast_products` | 방송과 상품의 다대다 관계. `(broadcast_id, product_id)`와 `(broadcast_id, display_order)` 각각 UNIQUE. `display_order = 0`을 대표 상품으로 읽음 | 연결 API가 정확한 상품 ID와 순서를 기록. 중복 재요청은 기존 연결 반환. 순서 배정과 동시 처리 규칙 협의 |

상품은 방송 연결 없이 존재할 수 있다. 저장 후 방송을 붙일 때 같은 상품 ID를 재사용한다. 분리 목표에서는 상품 서비스가 상품 원본을, 라이브 서비스가 방송과 상품 연결을 관리하는 안을 검토한다. 서비스 DB 사이의 상품 참조는 직접 FK 대신 API 검증이나 합의된 조회 데이터로 처리한다.

설명 컬럼 추가 시 기존 시드, 크롤러, 검색·상품 상세 응답과의 호환성을 검증한다. 되돌릴 때는 설명을 사용하는 앱과 API를 먼저 되돌리고, 새로 입력된 설명이 있으면 컬럼 데이터는 보존한다. [API 연결 요청과 검증 기준](changes/issue-119-admin-product-integration/SPEC.md)
