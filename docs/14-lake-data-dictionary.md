# 14. Silver·Gold 데이터사전

> 기준일: `2027-01-01` · HDFS Silver·Gold 표와 그 결과가 들어가는 DB 표의 컬럼 설명입니다. `pipeline/silver/`와 `pipeline/gold/` 코드를 기준으로 정리했습니다. 2027-01-01에 운영 HDFS의 17개 표와 컬럼 이름·형식·키 중복을 대조했고 차이가 없었습니다.
>
> 지표의 이름과 뜻은 [12-data-standard-terms.md](12-data-standard-terms.md)를 따릅니다. 서비스 DB의 컬럼은 [META# 등록 엑셀](data-standard/meta-sharp-table-column.xlsx), 실행 방법은 [Spark 잡 안내](../pipeline/script/README.md)에서 찾습니다.

## 1. 한눈에 보기

| 단계 | 표 | 한 행의 단위 | 주로 쓰는 곳 |
| --- | --- | --- | --- |
| Silver | [`broadcasts`](#broadcasts) | 방송 1개 | Gold의 방송 키 |
| Silver | [`studio_sessions`](#studio_sessions) | 송출 세션 1개 | 종료 방송 선별 |
| Silver | [`orders`](#orders) | 주문 1건 | 결제·환불·취소 지표 |
| Silver | [`order_items`](#order_items) | 주문 상품 1줄 | 금액·수량 지표 |
| Silver | [`payment_dates`](#payment_dates) | 주문 × 결제일 | 다시 계산할 날짜 |
| Silver | [`broadcast_likes`](#broadcast_likes) | 종료 방송 1개 | 좋아요 수 |
| Silver | [`broadcast_watches`](#broadcast_watches) | 시청 시작 1회 | 누적 시청 수 |
| Silver | [`product_views`](#product_views) | 상품 조회 1회 | 상품 조회수 |
| Silver | [`video_assets`](#video_assets) | 영상 1개 | 현재 Gold에서 쓰지 않음 |
| Silver | [`chat`](#chat) | 채팅 메시지 1개 | 채팅 수, 감성 분석 |
| Silver | [`security/alerts`](#securityalerts) | 보안 경보 1건 | 보안 Gold |
| Silver | [`security/connections`](#securityconnections) | 네트워크 연결 1건 | 보안 Gold |
| Gold | [`chat-daily`](#chat-daily) | 발송일 × 방송 | `analytics-daily` |
| Gold | [`analytics-daily`](#analytics-daily) | 실행 × 집계일 × 방송 | Admin DB `admin_analytics_results` |
| Gold | [`security/hourly_summary`](#securityhourly_summary) | 날짜 × 시간 × 서비스 | Admin DB `admin_security_hourly` |
| Gold | [`security/sid_daily`](#securitysid_daily) | 날짜 × 탐지 규칙 × 메시지 × 서비스 | Admin DB `admin_security_sid_daily` |
| Gold | [`security/inbound_clients`](#securityinbound_clients) | 날짜 × 접속 IP | Admin DB `admin_security_inbound_clients` |
| Gold | [`popular_keywords`](#popular_keywords) | 검색어 1개 | User DB에 바로 저장 |

- 경로는 운영 기본값입니다. Silver는 `/silver/enshora/<표>`, Gold는 `/gold/enshora/<표>`입니다. 미리보기 실행은 `/test/` 아래 경로를 씁니다.
- 날짜는 KST 기준입니다. 예외로 인기 검색어는 UTC로 계산하고, DB의 `gold_updated_at`·`model_run_at`과 보안 표의 탐지 시각은 UTC로 저장합니다.
- 차원 표는 따로 없습니다. `analytics-daily`는 날짜와 방송을 키로 두고 지표를 옆으로 펼친 넓은 사실 표입니다.

## 2. Silver 공통 정제 규칙

| 규칙 | 적용 표 | 내용 |
| --- | --- | --- |
| 최신 상태만 남김 | `broadcasts`, `studio_sessions`, `orders`, `order_items`, `video_assets` | 같은 ID의 변경 기록 중 Kafka 파티션과 오프셋이 가장 뒤인 한 건을 고르고, 그 기록이 삭제면 뺍니다 |
| 생성 기록만 사용 | `broadcast_watches`, `product_views` | 새로 만들어진 기록(`op=c`)만 읽고 같은 ID는 한 번만 남깁니다. 필요한 값이 비어 있으면 뺍니다 |
| 시각 형식 통일 | `broadcasts`, `studio_sessions`, `orders`, `payment_dates`, `chat` | 초(10자리)·밀리초(13자리)·마이크로초(16자리) 숫자와 날짜 문자열을 시각 형식으로 바꿉니다 |
| 회원 ID 제외 | 모든 서비스·채팅 표 | 주문의 `user_id`와 송출 세션의 `operator_user_id`는 Bronze에 저장하기 전에 지웁니다. 좋아요의 `user_id`는 Bronze에 남지만 Silver에는 넣지 않습니다 |
| 전체 다시 쓰기 | `chat`을 뺀 모든 표 | Silver 작업을 실행할 때마다 Bronze를 다시 읽어 표 전체를 바꿉니다. `chat`은 방송별 폴더만 바꿉니다 |

## 3. Silver — 서비스 데이터

만드는 코드는 `pipeline/silver/silver_compact.py`입니다. '원본'은 CDC 메시지 안의 컬럼 이름입니다.

### broadcasts

토픽 `enshora.live.broadcast.v1` · 키 `broadcast_id`

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `broadcast_id` | long | `id` | 방송 ID |
| `route_key` | string | `route_key` | 방송 주소 키. Gold에서는 `broadcast_key`로 부릅니다 |
| `title` | string | `title` | 방송 제목 |
| `broadcast_type` | string | `broadcast_type` | `live`, `clip`, `replay` |
| `started_at` | timestamp | `started_at` | 방송 시작 시각 |
| `ended_at` | timestamp | `ended_at` | 방송 종료 시각 |

Gold는 이 표에서 `broadcast_id`와 `route_key`만 씁니다. 종료 여부는 `studio_sessions`로 판단합니다.

### studio_sessions

토픽 `enshora.live.studio-session.v1` · 키 `session_id`

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `session_id` | long | `id` | 송출 세션 ID |
| `broadcast_id` | long | `broadcast_id` | 방송 ID |
| `stream_status` | string | `stream_status` | `idle` 대기, `publishing` 송출 중, `ended` 종료 |
| `started_at` | timestamp | `started_at` | 송출 시작 시각 |
| `ended_at` | timestamp | `ended_at` | 송출 종료 시각 |

Gold는 송출 중인 세션이 없고, 마지막 종료 후 유예시간(`END_GRACE_MINUTES`)이 지난 방송만 집계합니다.

### orders

토픽 `enshora.commerce.order.v2` · 키 `order_id`

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `order_id` | long | `id` | 주문 ID |
| `status` | string | `status` | `pending` 결제 대기, `paid` 결제 완료, `cancelled` 취소, `refunded` 환불 |
| `paid_at` | timestamp | `paid_at` | 결제 시각 |
| `cancelled_at` | timestamp | `cancelled_at` | 취소 시각 |
| `refunded_at` | timestamp | `refunded_at` | 환불 시각 |
| `total_amount` | long | `total_amount` | 주문 총액(원). Gold 금액은 `order_items`로 계산하므로 쓰지 않습니다 |

### order_items

토픽 `enshora.commerce.order-item.v2` · 키 `item_id`

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `item_id` | long | `id` | 주문 상품 ID |
| `order_id` | long | `order_id` | 주문 ID |
| `source_broadcast_id` | long | `source_broadcast_id` | 상품을 담은 방송 ID. 비어 있으면 방송 매출에 넣지 않습니다 |
| `list_price_snapshot` | long | `list_price_snapshot` | 주문 당시 정가(원) |
| `discount_rate_snapshot` | long | `discount_rate_snapshot` | 주문 당시 할인율(%) |
| `quantity` | long | `quantity` | 수량 |

### payment_dates

토픽 `enshora.commerce.order.v2` · 키 `order_id` + `metric_date`

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `order_id` | long | 변경 전·후의 `id` | 주문 ID |
| `metric_date` | date | 변경 전·후의 `paid_at` | 한 번이라도 기록된 결제일 |

나중에 `paid_at`이 지워져도 예전 결제일의 Gold를 다시 계산하려고 둡니다. 금액이나 건수를 세는 표가 아닙니다.

### broadcast_likes

토픽 `enshora.live.like.v1` · 키 `broadcast_id`

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `broadcast_id` | long | `broadcast_id` | 종료된 송출 세션이 있는 방송 ID |
| `like_count` | long | 계산 | 가장 늦은 송출 종료 시각에 좋아요를 누른 상태인 회원 수 |

종료 시각까지의 기록에서 방송·회원별 마지막 상태를 고르고, 취소(`op=d`)는 0으로 셉니다. 종료 시각까지 좋아요 기록이 하나도 없는 방송은 행이 없습니다.

### broadcast_watches

토픽 `enshora.live.watch.v1` · 키 `watch_id`

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `watch_id` | long | `id` | 시청 기록 ID. 시험 기록(`WATCH_EXCLUDED_IDS`)은 뺍니다 |
| `broadcast_id` | long | `broadcast_id` | 방송 ID |
| `watched_at` | timestamp | `watched_at` | 시청 시작 시각 |

### product_views

토픽 `enshora.catalog.product-view.v2` · 키 `view_id`

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `view_id` | string | `view_id` | 조회 기록 ID |
| `broadcast_id` | long | `broadcast_id` | 상품을 연 방송 ID |
| `viewed_at` | timestamp | `created_at` | 상품 상세를 연 시각 |

### video_assets

토픽 `enshora.video.asset.v1` · 키 `asset_id`

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `asset_id` | long | `id` | 영상 ID |
| `broadcast_id` | long | `broadcast_id` | 연결된 방송 ID |
| `asset_type` | string | `asset_type` | 영상 종류. `clip` 숏클립, `replay` 다시보기 |
| `status` | string | `status` | 영상 상태. `processing` 처리 중, `published` 공개, `archived` 보관, `deleted` 삭제 |

## 4. Silver — 채팅

### chat

토픽 `enshora.live.chat.v1` · 키 `message_id` · 경로 `chat/broadcast_id=<방송 ID>/` · 코드 `pipeline/silver/chat_silver.py`

Gold 배치가 종료 방송을 처리할 때 만듭니다. 평소에는 최근 `REPROCESS_DAYS`일 안에 끝난 방송만 다시 만듭니다. 메시지마다 가장 최근 변경 기록 한 건만 남기며, 삭제된 메시지도 표시만 하고 행은 둡니다.

| 컬럼 | 형식 | 원본 | 설명 |
| --- | --- | --- | --- |
| `broadcast_id` | 폴더 이름 | `broadcast_id` | 방송 ID. 파일 안에는 없습니다 |
| `message_id` | long | `id` | 채팅 메시지 ID |
| `sent_at` | timestamp | `sent_at` | 발송 시각. 읽을 수 없으면 `NULL` |
| `metric_date` | date | `sent_at` | 발송일 |
| `ingest_date` | date | 수집 시각 | Bronze에 저장한 날짜 |
| `kafka_partition` | int | Kafka | 파티션 번호 |
| `kafka_offset` | long | Kafka | 파티션 안 순서 |
| `body_clean` | string | `body` | 앞뒤 공백을 지우고 전화번호 형식의 숫자를 `[전화번호]`로 가린 본문. 삭제됐거나 작업 종류가 누락된 채팅은 `NULL` |
| `is_deleted` | boolean | `op` | 삭제 여부 |
| `is_aggregation_eligible` | boolean | 계산 | 채팅 수에 넣을지 여부. 작업 종류(`op`)가 있고, 삭제되지 않았고, 발송 시각이 있어야 합니다 |
| `is_analysis_eligible` | boolean | 계산 | 감성 분석에 넣을지 여부. 위 조건에 더해 본문이 있어야 합니다 |
| `quality_reason` | string | 계산 | `정상`, `삭제`, `CDC 작업 누락`, `발송 시각 오류`, `본문 없음` |

회원 ID는 없지만 채팅 본문이 있어 맨 위 `chat` 폴더를 처음 만들 때 실행 계정만 접근하도록 권한을 `700`으로 정합니다. 이미 있는 폴더의 권한은 바꾸지 않습니다.

## 5. Silver — 보안

토픽 `enshora.security.network.v1` · 코드 `pipeline/silver/security_silver.py` · `event_date`별 폴더

같은 Kafka 메시지가 여러 번 저장됐으면 가장 늦게 수집한 한 건만 남깁니다. IP 주소가 있는 이 두 표와 Gold의 `inbound_clients`는 외부에 공유하지 않습니다.

### security/alerts

키 `kafka_partition` + `kafka_offset` · 탐지 규칙 번호(`sid`)가 없는 기록은 뺍니다.

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `kafka_partition`, `kafka_offset` | int, long | Kafka 메시지 위치 |
| `sensor` | string | 수집한 센서 이름 |
| `event_ts` | timestamp | 탐지 시각. 없으면 Kafka 시각 |
| `event_date` | date | 탐지일. 폴더 이름 |
| `proto` | string | 통신 프로토콜 |
| `src_addr`, `src_port` | string, int | 출발지 IP, 포트 |
| `dst_addr`, `dst_port` | string, int | 도착지 IP, 포트 |
| `gid`, `sid`, `rev` | long | 탐지 규칙의 묶음 번호, 규칙 번호, 개정 번호 |
| `msg` | string | 탐지 규칙 설명 |
| `action` | string | 센서가 기록한 처리 결과 |
| `service` | string | 센서가 알아낸 통신 종류 |
| `target_service` | string | 도착지 IP와 포트로 정한 서비스. `user`, `admin`, `video`, `live`, `media`, `frontend`, `edge`, `other` |

### security/connections

키 `kafka_partition` + `kafka_offset` · IP가 `NULL`인 기록, `fe80:`·`ff02:`·`224.`·`239.`로 시작하는 주소, 도착 포트 5353·5355는 뺍니다.

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `kafka_partition`, `kafka_offset` | int, long | Kafka 메시지 위치 |
| `sensor` | string | 수집한 센서 이름 |
| `event_ts` | timestamp | 연결 시각. 없으면 센서의 `ts`, 그것도 없으면 Kafka 시각 |
| `event_date` | date | 연결일. 폴더 이름 |
| `uid` | string | 센서가 붙인 연결 ID |
| `orig_h`, `orig_p` | string, int | 연결을 시작한 쪽의 IP, 포트 |
| `resp_h`, `resp_p` | string, int | 연결을 받은 쪽의 IP, 포트 |
| `proto`, `service` | string | 통신 프로토콜, 통신 종류 |
| `duration` | double | 연결 시간(초) |
| `orig_bytes`, `resp_bytes` | long | 시작한 쪽, 받은 쪽이 보낸 바이트 수 |
| `conn_state` | string | 연결 상태 코드 |
| `direction` | string | `inbound` HAProxy로 들어옴, `backend` HAProxy에서 나감, `other` 그 외 |
| `target_service` | string | `security/alerts`와 같은 기준 |

## 6. Gold — 방송 통계

코드는 `pipeline/gold/gold_batch.py`이며 매시 0분과 30분에 실행합니다.

### chat-daily

키 `metric_date` + `broadcast_id` · 경로 `chat-daily/metric_date=<발송일>/broadcast_id=<방송 ID>/`

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `metric_date`, `broadcast_id` | 폴더 이름 | 발송일, 방송 ID |
| `broadcast_key` | string | 방송 키 |
| `chat_count` | long | `is_aggregation_eligible`인 채팅 수. 모두 삭제된 날은 0 |
| `total_chat_count` | long | 감성 집계와 함께 보는 전체 채팅 수. 지금은 `chat_count`와 같은 값 |
| `positive_count`, `neutral_count`, `negative_count` | long | 긍정·중립·부정으로 분류한 채팅 수. 감성 분석을 하지 않으면 `NULL` |
| `analyzed_chat_count` | long | 감성을 분류한 채팅 수. 위 세 값의 합 |
| `model_name`, `model_version` | string | 감성 분석 모델 이름과 버전 |

감성 분석이 시간을 넘기면 이 표에 있던 이전 감성 값과 모델 정보를 그대로 둡니다.

### analytics-daily

키 `metric_date` + `broadcast_key` · 경로 `analytics-daily/<실행 ID>/metric_date=<집계일>/`

새로 집계한 결과는 실행마다 새 폴더에 저장하고, Admin DB `admin_analytics_results`에는 같은 키의 행을 갱신합니다. DB 적재까지 끝난 폴더에는 `_DB_COMMITTED` 파일이 생깁니다. 이 파일이 없으면 다음 실행이 같은 폴더를 다시 적재합니다.

| 컬럼 | 형식 | 만드는 데 쓴 Silver | 계산 방법 |
| --- | --- | --- | --- |
| `metric_date` | date | `payment_dates`, `studio_sessions` 등 | 집계일. 지표마다 기준 날짜가 다르며, 결제일과 방송 종료일은 값이 0이어도 행을 만듭니다. 값은 폴더 이름에 있고 파일 안에는 없습니다 |
| `broadcast_key` | string | `broadcasts` | 방송의 `route_key` |
| `sold_quantity` | long | `orders`, `order_items` | 결제일 기준, 현재 `paid`인 주문의 수량 합 |
| `sales_amount` | long | `orders`, `order_items` | 결제일 기준, 현재 `paid`인 주문의 상품 금액 합 |
| `gross_sales_amount` | long | `orders`, `order_items` | 결제일 기준, `paid`와 `refunded` 주문의 상품 금액 합 |
| `paid_order_count` | long | `orders`, `order_items` | 결제일 기준, `paid`와 `refunded` 주문 수 |
| `refund_amount` | long | `orders`, `order_items` | 환불일 기준, 환불 주문의 상품 금액 합 |
| `refunded_order_count` | long | `orders`, `order_items` | 환불일 기준, 환불 주문 수 |
| `cancelled_order_count` | long | `orders`, `order_items` | 취소일 기준, 현재 `cancelled`이고 `paid_at`이 비어 있는 주문 수 |
| `like_count` | long | `broadcast_likes` | 종료 시점의 좋아요 수. 방송 종료일 행에만 기록 |
| `watch_count` | long | `broadcast_watches` | 시청일 기준, 방송 종료 시각까지의 시청 시작 횟수 |
| `product_view_count` | long | `product_views` | 조회일 기준, 상품 조회 횟수. 종료 후 다시보기에서 연 것도 포함 |
| `chat_count`, `total_chat_count` | long | `chat` | 발송일 기준, `chat-daily`의 값 |
| `positive_count`, `neutral_count`, `negative_count`, `analyzed_chat_count` | long | `chat` | `chat-daily`의 감성 집계 |
| `model_name`, `model_version` | string | — | 감성 분석 모델 이름과 버전 |
| `load_mode` | string | — | DB에 어떤 컬럼을 갱신할지 정하는 값. HDFS에만 있음 |
| `gold_updated_at` | timestamp_ntz | — | 집계 실행 시각(UTC) |

- **주문 수**: 방송과 날짜별로 중복 없이 셉니다. 한 주문에 상품이 여러 개여도 1건입니다.
- **상품 금액**: `정가 × (100 − 할인율)%`를 10원 단위로 반올림한 뒤 수량을 곱합니다. 배송비는 넣지 않습니다.
- **DB에만 있는 컬럼**: `id`, `created_at`, `updated_at`, `model_run_at`. `model_run_at`은 감성 결과를 적재한 실행의 집계 시각입니다.
- **빈 값 처리**: 새로 계산한 `like_count`·`watch_count`·`product_view_count`가 `NULL`이면 DB의 기존 값을 유지합니다.

| `load_mode` | 쓰는 경우 | DB에서 갱신하는 값 |
| --- | --- | --- |
| `full` | 채팅 집계가 있고 감성 분석을 실행한 날. 분석한 채팅이 0건이어도 해당 | 모든 지표 |
| `no_sentiment` | 채팅 집계는 있고 감성 분석을 실행하지 못한 날 | 감성 값과 모델 정보를 뺀 지표 |
| `sales_only` | 판매 집계 날짜 중 이번 실행에 채팅 집계가 없는 날 | 판매, 좋아요, 시청, 상품 조회 |
| `watch_only` | 시청이나 상품 조회만 있는 날 | 시청, 상품 조회 |

모든 경우에 `gold_updated_at`도 갱신합니다.

## 7. Gold — 보안 통계

코드는 `pipeline/gold/security_gold.py`이며 매시 10분과 40분에 Bronze, Silver, Gold 순서로 실행합니다. 실행할 때마다 HDFS 표 전체를 바꿉니다. `ADMIN_JDBC_URL`이 설정돼 있으면 Admin DB에 새 값을 반영하고, `hourly_summary`의 날짜 범위에서 이번에 나오지 않은 옛 행은 지웁니다. 세 DB 표에는 `id`, `gold_updated_at`, `created_at`, `updated_at`이 더 있습니다.

### security/hourly_summary

키 `event_date` + `hour_kst` + `target_service` · DB `admin_security_hourly`

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `event_date`, `hour_kst` | date, int | 날짜와 시간(0~23시) |
| `target_service` | string | 대상 서비스 |
| `alert_count` | long | 경보 수 |
| `conn_count` | long | 연결 수. `direction`이 `inbound`나 `backend`인 것만 |
| `total_orig_bytes`, `total_resp_bytes` | long | 위 연결에서 시작한 쪽, 받은 쪽이 보낸 바이트 합 |

경보나 연결 중 하나만 있는 시간도 남기고 없는 값은 0으로 채웁니다.

### security/sid_daily

키 `event_date` + `sid` + `msg` + `target_service` · DB `admin_security_sid_daily`

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `event_date` | date | 탐지일 |
| `sid` | long | 탐지 규칙 번호 |
| `msg` | string | 탐지 규칙 설명 |
| `target_service` | string | 대상 서비스 |
| `alert_count` | long | 경보 수 |
| `first_seen_at`, `last_seen_at` | timestamp | 처음, 마지막 탐지 시각 |

DB에는 `msg`를 키에서 빼고 날짜·규칙·서비스별 한 행으로 합칩니다. 경보 수는 더하고, `msg`는 정렬했을 때 가장 뒤인 값 하나를 255자까지 저장합니다.

### security/inbound_clients

키 `event_date` + `orig_h` · DB `admin_security_inbound_clients` · `direction`이 `inbound`인 연결만 씁니다.

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `event_date` | date | 접속일 |
| `orig_h` | string | 접속한 쪽의 IP |
| `conn_count` | long | 연결 수 |
| `distinct_ports` | long | 접속한 포트의 가짓수 |
| `total_orig_bytes`, `total_resp_bytes` | long | 시작한 쪽, 받은 쪽이 보낸 바이트 합 |
| `first_seen_at`, `last_seen_at` | timestamp | 처음, 마지막 접속 시각 |

## 8. Gold — 인기 검색어

### popular_keywords

User DB 표 · 키 `keyword` · 코드 `pipeline/gold/popular_keywords.py` · 매시 1분과 31분부터 방송 Gold 성공을 확인한 뒤 실행

토픽 `enshora.catalog.search-event.v1`의 Bronze(`/bronze/enshora/search-events`)를 바로 집계하므로 Silver와 HDFS Gold 표가 없습니다. 0분·30분 기준 직전 24시간에 많이 검색한 순서로 최대 8개를 고르며, 같은 `event_id`는 한 번만 셉니다. 대소문자와 악센트만 다른 검색어는 하나로 합칩니다.

| 컬럼 | 형식 | 설명 |
| --- | --- | --- |
| `keyword` | VARCHAR(80) | 검색어 |
| `display_order` | SMALLINT UNSIGNED | 순위(1~8) |
| `is_active` | BOOLEAN | 지금 순위에 있는지 여부. 밀려난 검색어는 지우지 않고 `FALSE`로 바꿉니다 |

DB에는 `id`, `created_at`, `updated_at`도 있습니다. 검색 횟수는 저장하지 않습니다.

## 9. 고치는 기준

`pipeline/silver/`나 `pipeline/gold/`에서 컬럼이나 계산 방법을 바꾸면 이 문서도 같은 PR에서 고칩니다. 새 컬럼 이름은 [데이터 표준 용어](12-data-standard-terms.md)에서 먼저 찾습니다.
