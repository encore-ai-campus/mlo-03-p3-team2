# 12. 데이터 표준 용어

> 기준일: `2026-12-31` · META#에 등록할 용어의 이름·뜻·데이터 형식 기준입니다. 도입 계획은 [11-dataware-meta-sharp.md](../11-dataware-meta-sharp.md), 변경 기록은 [057 PLAN](../changes/057-data-standard-terms/PLAN.md)에 있습니다.
>
> 전체 단어·용어·동의어·공통코드와 컬럼 연결은 [표준 엑셀 초안](standard-word-list.xlsx)에서 찾습니다. 엑셀과 이 문서가 다르면 이 문서를 따릅니다.

## 1. 이름 규칙

- 한 용어는 한 가지 뜻만 가집니다. 환불처럼 값이 달라지는 조건은 정의에 적습니다.
- 끝 단어로 종류를 구분합니다: 금액 `_amount`, 건수 `_count`, 상품 수량 `quantity`, 비율 `_rate`, 일시 `_at`, 날짜 `_date`, 여부 `is_`.
- 원본 테이블의 식별자는 `id`, 다른 테이블에서 참조할 때는 `<대상>_id`입니다.
- 자기 자신의 주소 키는 `route_key`, 다른 데이터에서 어느 방송인지 가리킬 때는 `broadcast_key`입니다.

## 2. 결제·주문 지표

| 표준 용어 | 영문 이름 | 정의 | 쓰지 않는 말 |
| --- | --- | --- | --- |
| 총결제액 | `gross_sales_amount` | 결제된 금액의 합. 이후 환불된 금액도 포함. 결제일 기준 | 총매출 |
| 환불액 | `refund_amount` | 환불된 금액의 합. 환불일 기준 | 취소 금액 |
| 결제금액 | `sales_amount`, `paid_order_amount` | 결제된 금액에서 환불된 주문을 뺀 금액 | 매출, 결제 완료 매출 |
| 결제 주문 수 | `paid_order_count` | 결제가 완료된 주문 수. 이후 환불된 주문도 포함 | 결제 완료 주문, 주문 수 |
| 결제 상품 수 | `sold_quantity` | 결제된 상품 수량. 환불된 주문 제외 | 판매 수량 |
| 환불 주문 수 | `refunded_order_count` | 결제 후 환불된 주문 수 | 취소 주문 |
| 결제 전 취소 | `cancelled_order_count` | 결제하지 않고 취소한 주문 수 | 환불 |
| 판매가 | `sale_price` | 정가에 할인율을 적용한 10원 단위 가격. 저장하지 않고 계산 | 할인가 |

- `paid_order_amount`는 주문 총액(배송비 포함), `sales_amount`는 방송에서 담은 상품 금액의 합입니다. 현재 배송비는 모두 0원입니다.
- 일별 집계의 결제금액은 결제일에 반영되므로, 하루 단위로는 `총결제액 − 환불액`과 다를 수 있습니다.
- 한 주문에 여러 방송의 상품이 있으면 방송별 결제 주문 수는 방송마다 1건입니다.
- 결제는 별도 테이블 없이 `orders`의 `paid_at`·`payment_kind`·`payment_request_id`로 관리합니다. 현재는 모두 테스트 결제입니다.

## 3. 시청·반응 지표

| 표준 용어 | 영문 이름 | 정의 | 상태 |
| --- | --- | --- | --- |
| 동시 시청자 수 | `viewer_count` | 지금 라이브를 보고 있는 접속 수 | 저장하지 않는 실시간 값 |
| 최대 동시 시청자 수 | `peak_viewer_connections` | 송출 중 동시 시청자 수의 최댓값 | 057 배포 이후 방송부터 기록 |
| 누적 시청 수 | `watch_count` | 라이브 시청 시작 횟수. 5분 안 재접속은 제외, 이후 재방문은 포함 | 원본 `broadcast_watches`, 일별 집계와 관리자 화면에 사용 |
| 상품 조회수 | `product_view_count` | 방송에서 상품 상세를 연 횟수. `view_id` 중복 제외 | 원본 `product_views`, 일별 집계와 관리자 화면에 사용 |
| 조회수 | `view_count` | 영상이 재생된 총 횟수 | 다시보기만 재생할 때 증가([063 PLAN](../changes/063-replay-view-count/PLAN.md)). 라이브·숏클립은 초기 값만 있음. 관리자 화면에 표시하지만 전환율 계산에는 쓰지 않음 |
| 전환율 | `conversion_rate` | 결제 주문 수 ÷ 누적 시청 수 × 100 | 관리자 화면에서 조회 기간에 시청 기록이 있는 방송만 골라 계산([065 PLAN](../changes/065-admin-conversion-rate/PLAN.md)). DB에는 저장하지 않음 |
| 좋아요 수 | `like_count` | 좋아요를 누른 회원 수 | 사용 중 |
| 채팅 수 | `chat_count` | 삭제되지 않은 채팅 수 | 사용 중 |

값이 없으면 `NULL`(수집 전), 수집했는데 없으면 `0`으로 구분합니다.

### 채팅 감성 지표

운영 집계는 KcELECTRA 모델로 종료된 방송의 채팅을 분류합니다. 모델이 추정한 값이며 정확도는 아직 검증하지 않았습니다.

| 표준 용어 | 영문 이름 | 정의 |
| --- | --- | --- |
| 긍정 채팅 수 | `positive_count` | 긍정으로 분석한 채팅 수 |
| 중립 채팅 수 | `neutral_count` | 중립으로 분석한 채팅 수 |
| 부정 채팅 수 | `negative_count` | 부정으로 분석한 채팅 수 |
| 분석 채팅 수 | `analyzed_chat_count` | 감성을 분석한 채팅 수. 긍정·중립·부정 채팅 수의 합 |
| 전체 채팅 수 | `total_chat_count` | 분석 대상 여부와 관계없는 채팅 수. 지금은 `chat_count`와 같은 값이며, 삭제됐거나 발송 시각을 읽을 수 없는 채팅은 제외 |
| 모델명 | `model_name` | 감성 분석 모델 이름 |
| 모델 버전 | `model_version` | 감성 분석 모델 버전 |
| 모델 실행 일시 | `model_run_at` | 감성 결과를 만든 집계의 실행 시각(UTC) |

- 감성 비율은 긍정·중립·부정 채팅 수를 각각 분석 채팅 수로 나눈 값입니다. 화면에서 계산하고 DB에는 저장하지 않습니다.
- 감성 건수는 분석한 적이 없으면 `NULL`, 분석했는데 해당 채팅이 없으면 `0`입니다. 분석이 시간을 넘기면 이전 결과를 유지합니다.

## 4. 방송·영상

| 표준 용어 | 코드값·이름 | 비고 |
| --- | --- | --- |
| 라이브 | `live` | |
| 숏클립 | `clip` | 이음동의어: 쇼츠, 클립. 화면 주소 `/shorts`는 유지 |
| 다시보기 | `replay` | 이음동의어: 리플레이 |

### 방송 키와 영상 키

| 이름 | 쓰는 경우 | 현재 쓰는 곳 |
| --- | --- | --- |
| `route_key` | 자기 자신의 주소 키 | 방송 `broadcasts`, 영상 `video_assets`, 방송 복사본 `broadcast_catalog`(원본과 같은 이름 유지) |
| `broadcast_key` | 다른 데이터에서 방송을 가리킬 때 | User 상품 API, Video 응답 API, Admin 집계, Live 검색 결과·크롤러 조회 조건 |

- 영상의 `route_key`는 방송 키가 아닙니다. 한 방송에 영상이 여러 개일 수 있습니다.
- Live 검색 결과의 `broadcast_key`는 `broadcast_title`과 짝을 이루는 이름이므로 유지합니다.
- Video 응답 API도 연결 방송 키로 `broadcast_key`를 반환합니다([057 PLAN](../changes/057-video-broadcast-key/PLAN.md)).

## 5. 데이터 형식과 남은 차이

| 형식 | 표준 | 현재 다른 곳 |
| --- | --- | --- |
| 금액 | 0 이상 정수(원). 거래 `INT UNSIGNED`, 합계 `BIGINT UNSIGNED` | 없음 |
| 방송 키 | 원본 기준 `VARCHAR(50)` | Video 방송 복사본 120자, Admin 집계 64자(원본보다 길어 값은 안전) |
| 영상 키 | `VARCHAR(120)` | 없음 |
| 방송·영상 제목 | `VARCHAR(255)` | Live·User 200자 |
| URL | `VARCHAR(2048)` | Video 500자 |
| 방송 유형 | `VARCHAR(20)` | Live·Admin 16자 |

제목·URL·방송 유형은 별도 R3 작업으로 승인받아 긴 쪽에 맞춥니다. 방송 키는 값이 잘리지 않으므로 급하게 바꾸지 않습니다.

## 6. 등록하지 않는 용어

- **채널·팔로우**: 제거된 기능입니다. 옛 `enshora` DB에만 남아 있으므로 META# 수집 대상에서 이 DB를 제외합니다.
- **감성(긍정·중립·부정)**: 값은 집계하고 있지만 META#에서는 미사용, 표준 엑셀에서는 보류로 표시돼 있습니다. 등록하기 전까지 이름과 뜻은 [채팅 감성 지표](#채팅-감성-지표)를 따릅니다.

## 7. 참고한 기준

- [Google 애널리틱스 측정항목](https://support.google.com/analytics/answer/9143382?hl=ko): 거래는 구매 완료 횟수, 총 구매 수익은 환불을 빼기 전, 구매 수익은 환불을 뺀 금액입니다.
- [Shopify 매출 보고서](https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/default-reports/sales-report): 총매출과 순매출을 나누고 반품은 순매출에서 뺍니다.
- [YouTube 실시간 스트림 측정항목](https://support.google.com/youtube/answer/2853833?hl=ko): 동시 시청자 수, 최대 동시 시청자 수, 조회수를 구분합니다.
- [TikTok LIVE 쇼핑 지표](https://ads.tiktok.com/help/article/key-reporting-metrics-for-live-shopping-ads?lang=en): 재방문을 포함한 조회와 중복을 뺀 시청자를 구분합니다.
- [네이버 숏클립 소개](https://navercorp.com/media/pressReleasesDetail?seq=30339): 짧은 쇼핑 영상을 숏클립이라고 부릅니다.
- 전환율의 분모는 서비스마다 다릅니다. Enshora는 수집 중인 값에 맞춰 누적 시청 수로 정했습니다.
