# 관리자 누적 시청·상품 조회 집계 — PLAN

- 관련: [#245](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/245) · [결제 집계 계획](../041-admin-analytics-metrics/PLAN.md)
- 위험도 R3 · 담당 이자연(Admin·프론트·집계) · 협업 Live, User, 파이프라인 담당
- 상태: 1·2단계 구현·격리 YARN 검증·운영 Admin DB 적용 완료 · 병합과 Spark 반영 대기.

## 1단계 — 누적 시청 연결

- Live 담당과 시청 토픽의 운영 샘플 및 발행 시작 시점 확인. `enshora.live.watch.v1`을 Bronze에 연결한다.
- 기존 Bronze 체크포인트를 보존하고 격리 체크포인트와 HDFS 경로에서 새 토픽의 시작 오프셋, 재시작, 기존 토픽의 누락 여부를 확인한다. 운영 수집 전환은 파이프라인 담당과 조율한다.
- Silver는 생성 이벤트에서 `id`로 중복을 제거하고 문서에 기록된 운영 시험 이벤트를 제외한다. `watched_at` UTC 마이크로초를 KST 집계일로 변환하고 방송 ID를 `broadcast_key`에 연결한다.
- 종료 방송의 일별 `watch_count`를 통합 HDFS Gold에 넣고 공개본에서 Admin DB에 적재한다. 시청 수는 재접속 제외 규칙이 적용된 시청 시작 건수로 표시한다.
- Admin SQL 마이그레이션과 신규 설치 스키마에 nullable 열을 추가한다. `/api/admin/analytics/results`와 관리자 카드·방송별 표를 연결한다. 수집 범위가 확인된 0건과 미수집(NULL)을 구분한다.
- 전환율은 같은 방송·기간·대상 범위의 결제 완료 주문 수와 누적 시청 수로 계산하는 안을 협의한다. 누적 시청이 미수집이거나 0이면 비율을 표시하지 않는다. 주문 생성 수는 결제 주문 수와 별도 지표로 정의를 확정한다.

## 2단계 — 상품 조회 CDC 반영 후 연결

- User/CDC 담당이 운영 커넥터에 `product_views`를 등록하고 [신규 발행을 확인했다](../044-user-product-view-cdc/REVIEW.md). 과거 기록은 백필하지 않는다.
- 1단계 수집 절차를 적용한다. Silver는 `enshora.catalog.product-view.v2`의 생성 이벤트를 읽고 `view_id` 중복을 제거한다.
- 조회일(KST)과 종료 방송별로 `product_view_count`를 집계해 Gold, Admin DB/API, 화면에 연결한다. 종료 이후 다시보기의 조회도 포함한다. 클립과 상시 반복 라이브는 종료 방송 집계 대상에서 제외한다.
- 시청·상품 조회만 있는 날짜는 기존 Gold의 `watch_only`로 적재한다. 새 수치가 NULL이면 해당 열의 기존 값을 유지하고, 이전 Gold 공개본의 누락 열은 NULL로 읽는다.

## 검증과 적용

- 격리 환경에서 중복, KST 자정 경계, 시험 이벤트 제외, 누락·0건, 재실행, 기존 결제·채팅·좋아요 보존을 확인한다.
- 단계별로 방송 한 건의 Kafka → Bronze → Silver → HDFS Gold → Admin DB → API → 화면 값을 대조한다. 검증 결과는 REVIEW.md에 남긴다.
- 승인 후 운영 반영 순서는 Admin DB 마이그레이션 → Admin API → Spark 수집·집계 → 프론트다. 운영 DB 적용은 별도 승인 전까지 보류한다.

## 롤백

- 화면을 이전 버전으로 되돌리고 새 Gold 적재를 중단한 뒤 Spark와 Admin API를 이전 버전으로 복구한다. nullable 열과 기존 집계 결과는 보존한다.
- Gold·API·화면 롤백 중에는 Bronze 버전과 체크포인트를 함께 유지한다. 수집 장애는 체크포인트를 보존하고 재개 후 오프셋·적재 건수를 대조한다. 새 스키마의 미적재 Gold 공개본은 보존한다.
- 집계 오류가 있으면 원본과 Gold 공개본을 보존하고 영향받은 방송·날짜를 특정한다. 운영 DB 정정은 별도 승인 후 해당 범위만 재집계한다.
