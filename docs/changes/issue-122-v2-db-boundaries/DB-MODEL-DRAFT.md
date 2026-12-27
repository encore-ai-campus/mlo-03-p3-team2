# #122 v2 서비스 DB 경계·데이터 모델 초안

상태 **초안·팀 합의 전** · 기반: main의 v2 SQL과 #119 사용자 상품 범위 · 관련 이슈 [#122](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/122)

이 문서는 현재 v2 단일 스키마를 네 서비스 DB로 나눌 때의 제안이다. 운영 DB를 조회하거나 변경하지 않았고, DDL도 만들거나 실행하지 않았다. v1 테이블을 적은 기존 docs/01-service-rdb-boundaries.md는 이 문서와 별도로 보존한다.

## 1. 기준과 권장 구조

- 처음에는 MariaDB 한 인스턴스 안에 admin, user, live, video 논리 DB 네 개를 둔다. 네 개의 물리 MariaDB 서버를 만드는 뜻은 아니다.
- 각 서비스는 자기 논리 DB에만 직접 접속하고 전용 DB 계정과 최소 권한을 쓴다.
- 같은 서비스 DB 안에서는 FK를 유지한다. 서비스 DB 사이에는 FK나 직접 SQL JOIN을 두지 않고, API 또는 이벤트로 ID 유효성과 조회 데이터를 맞춘다.
- MariaDB가 원본이다. Elasticsearch는 네 콘텐츠 유형의 검색 복사본, MongoDB는 우선 상품 상세 읽기 모델로 둔다.
- 화면이 지금 필요로 한다는 이유만으로 검색·상세 데이터를 원본 DB 여러 곳에 복제하지 않는다. 지연 허용치와 실제 쿼리 병목을 정한 다음 조회본을 만든다.

```mermaid
flowchart LR
  subgraph ADMIN[enshora_admin]
    A[admin_accounts]
  end
  subgraph USER[enshora_user]
    U[users]
    C[channels]
    P[products]
    CART[carts / cart_items]
    ORD[orders / order_items]
    U --> CART
    U --> ORD
    C --> P
    P --> CART
    P --> ORD
  end
  subgraph LIVE[enshora_live]
    CAT[categories]
    B[broadcasts]
    BP[broadcast_products]
    CHAT[chat_messages]
    CAT --> B
    B --> BP
    B --> CHAT
  end
  subgraph VIDEO[enshora_video]
    V[live_videos]
    S[short_videos]
  end
  P -. product_id / API validation .-> BP
  C -. channel_id / API validation .-> B
  B -. broadcast_id / external reference .-> V
  P -. product events .-> ES[Elasticsearch indexes]
  B -. live events .-> ES
  V -. video events .-> ES
  S -. short events .-> ES
  P -. product detail projection .-> MDB[MongoDB product_details]
```

실선은 같은 DB 안 FK, 점선은 DB 사이 ID·이벤트 관계 제안이다. 점선에 FK를 만들지 않는다.

## 2. 서비스별 원본 테이블 제안

| 논리 DB | 원본 테이블 | 현재 v2 SQL에서 확인한 역할·조정점 |
|---|---|---|
| enshora_admin | admin_accounts (신규) | 로그인 ID, 이메일, password_hash, 관리자 role, is_active, 시각. users의 admin 행을 옮기는 방법과 ID 보존을 정한다. |
| enshora_user | users, channels, channel_follows, products, carts, cart_items, orders, order_items, popular_keywords | 일반 회원·채널·상품·재고·장바구니·주문. 채널을 user가 소유한다는 #119 제안과 맞춘다. popular_keywords는 1차에 user 검색 설정으로 두되 담당 확정이 필요하다. |
| enshora_live | categories, broadcasts, broadcast_tags, broadcast_products, broadcast_likes, chat_messages, studio_sessions | 방송 운영·방송과 상품 연결·실시간 상호작용. user_id, channel_id, product_id는 외부 서비스 ID가 된다. |
| enshora_video | live_videos, short_videos (v2 SQL에 없음) | 다시보기와 쇼츠 메타데이터의 원본. 현재·기존 DB와 API에서 실제 컬럼, ID, 미디어 URL을 대조한 뒤 DDL을 정한다. |

### 현재 v2 테이블 필드 요약

모든 현재 v2 테이블에는 id, created_at, updated_at이 있다. 아래는 핵심 필드 요약이며 완전한 컬럼 사전은 아니다.

| 제안 DB | 테이블 | 핵심 필드 |
|---|---|---|
| admin | admin_accounts (신규) | login_id, email, password_hash, role, is_active |
| user | users | login_id, email, password_hash, role, is_active |
| user | channels | name, avatar_emoji, avatar_url |
| user | channel_follows | user_id, channel_id |
| user | products | product_key, channel_id, name, image_url, list_price, discount_rate, stock_qty, is_free_shipping, is_active(추가 제안) |
| user | carts, cart_items | user_id, cart_id, product_id, source_broadcast_id, quantity |
| user | orders, order_items | order_number, user_id, status, product_id, source_broadcast_id, 가격·상품 스냅샷, quantity |
| user | popular_keywords | keyword, display_order, is_active |
| live | categories | code, name, icon_emoji, display_order |
| live | broadcasts | route_key, channel_id, category_id, broadcast_type, title, video_title, thumbnail_url, video_url, duration_sec, view_count, started_at, ended_at |
| live | broadcast_tags | broadcast_id, tag_name, display_order |
| live | broadcast_products | broadcast_id, product_id, display_order |
| live | broadcast_likes | broadcast_id, user_id, tap_count |
| live | chat_messages | broadcast_id, user_id, body, sent_at |
| live | studio_sessions | broadcast_id, operator_user_id, stream_status, is_muted, peak_viewer_connections, started_at, ended_at |
| video | live_videos, short_videos (신규 설계 필요) | v2 기준 컬럼은 아직 없음. 원본 DB·API 인벤토리 후 정의 |

### v2 테이블 이동 시 주의할 참조

- users의 role은 현재 user/admin 값을 함께 허용한다. 분리 시 일반 계정은 users에, 관리자 계정은 admin_accounts에 둔다. 두 DB의 ID가 겹칠 수 있으므로 JWT 주체와 로그에는 admin/user 종류를 포함한다.
- products는 user 소유다. #119의 비활성화 범위를 위해 is_active를 추가하는 안이며, 행과 ID는 보존한다. 같은 서비스의 cart_items.product_id와 order_items.product_id FK는 유지한다.
- broadcasts와 broadcast_products는 live 소유다. broadcast_products.product_id는 user 상품 ID를 저장하지만 서비스 간 FK는 제거하고 live가 user API로 상품 존재·활성 상태를 확인한다.
- user의 cart_items.source_broadcast_id와 order_items.source_broadcast_id는 live 방송 ID를 보관한다. DB 간 FK 없이 ID만 저장하고, 요청 시 live 방송의 유효성을 확인한다.
- broadcasts.channel_id는 user의 channels를 참조한다. 방송 생성 때 live가 user의 채널 API를 통해 존재·권한을 확인한다.
- broadcasts.category_id는 방송 입력에 쓰이므로 categories를 live 소유로 두는 안이다. 카테고리를 공통 기준정보로 볼지 live가 관리할지는 #122에서 확인한다.
- broadcast_likes.user_id, chat_messages.user_id, studio_sessions.operator_user_id도 user 계정의 ID를 외부 참조로 사용한다. admin이 방송을 운영할 때 operator 주체를 user와 구분하는 규칙은 인증 계약에서 정한다.
- 기존 v2 broadcasts는 broadcast_type으로 live, clip, replay를 함께 표현하고 video_url·duration_sec도 가진다. 권장 방향은 방송 예약·상태는 live, 재생 가능한 다시보기·쇼츠 메타데이터는 video가 소유하는 것이다. 전환 전 기존 고객 응답을 유지할 조회 조합과 중복 필드를 정해야 한다.

## 3. Elasticsearch·MongoDB 역할

| 저장소 | 제안 역할 | 데이터 흐름·주의 |
|---|---|---|
| Elasticsearch | 상품·라이브·다시보기·쇼츠 통합검색 | 한 클러스터 안에서 유형별 인덱스를 분리한다. 결과 공통 필드는 type, source_id, title, image_url, channel, 이동 URL을 제안한다. 원본 쓰기는 하지 않는다. |
| MongoDB | 상품 상세 읽기 모델 | product_id 하나당 상세 문서 하나를 제안한다. 상품 원본은 user MariaDB에 남긴다. MongoDB 값으로 주문 가격·재고를 확정하지 않는다. |

상품 등록·수정·비활성 이벤트가 검색 색인과 상세 문서를 갱신하는 흐름은 목표안이다. 현재 저장소에는 MongoDB consumer가 있지만 백엔드 발행기·Outbox 연동은 연결되어 있지 않다. 원본 저장과 이벤트 전달 보장을 위해 Outbox를 권장하며, CDC와 폴링 중 전달 방법은 운영 구성·복구 절차를 확인한 뒤 선택한다. 초기 적재, 중복, 삭제, 재처리, 색인 지연 기준도 정해야 한다.

상품 상세에서 어느 필드를 MongoDB에 포함할지와 가격·재고 허용 지연, 라이브·다시보기·쇼츠 각각에 MongoDB 문서가 필요한지는 #122에서 병목·화면 기준을 보고 결정한다.

## 4. 이관 전 결정할 항목

1. 네 서비스 각각의 원본 테이블과 DB 계정 권한
2. admin_accounts 분리 뒤 로그인 ID·이메일 중복 허용 범위와 기존 ID·password_hash 이관 방식
3. channel/category 소유권 및 서비스 간 입력 검증 API
4. broadcasts의 live/replay/clip과 video URL·duration 책임, 기존 검색·상세 API 호환 경로
5. products.is_active가 고객 검색·상세·장바구니·주문·진행 중 방송 연결에 미치는 규칙
6. MariaDB 원본 → Elasticsearch 네 유형 인덱스, MongoDB 상품 상세 문서의 필드·갱신 지연·초기 적재
7. 이벤트 발행자·소비자, Outbox 적용, CDC 또는 폴링, 중복·재처리·장애 복구
8. 기존 행·ID·FK 매핑과 검증, 쓰기 전환, 롤백 및 원본 DB 보존 기간

## 5. 다음 작업

| 단계 | 결과물 | 담당 |
|---|---|---|
| 1 | 이 초안에서 테이블 주인과 위 결정 항목 합의 | admin·user·live·video 백엔드, DB·인프라, 기획·프론트 |
| 2 | 합의된 ERD와 데이터 사전, 서비스별 MariaDB DDL/마이그레이션 초안 | DB 설계·서비스 백엔드 |
| 3 | 각 서비스 계정 권한·연결 설정, 이관·검증·복구 시나리오 | 백엔드·인프라·DB |
| 4 | 검색·상세 API와 화면 응답 계약을 검증 후 Elasticsearch/MongoDB 연결 범위 결정 | 검색·상품 상세 담당 |

1차 설계 리뷰가 끝나기 전에는 운영 DB에 DDL을 실행하지 않는다. 실제 스키마 변경은 프로젝트 마이그레이션 규칙과 기존 Alembic 구성 여부를 확인해 작성한다.
