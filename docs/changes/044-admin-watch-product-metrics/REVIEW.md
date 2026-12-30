# #245 누적 시청 집계 — REVIEW

- Bronze 구독에 시청 CDC를 추가했다. Silver는 생성 이벤트만 읽고 시청 ID 중복과 시험 기록을 제외한다. 종료 방송의 시청 시작 횟수를 KST 날짜별로 Gold와 Admin DB에 전달한다.
- 시청만 있는 날짜는 시청 열만 갱신한다. 이전 Gold 공개본에 시청 열이 없어도 읽을 수 있으며, 새 집계가 NULL인 경우 기존 값을 유지한다.
- Admin API와 화면의 카드·방송별 표에 누적 시청 수를 연결했다. 수집 완전성을 증명할 수 없는 빈 날짜는 NULL로 유지한다.
- 격리 MariaDB 13.0에서 008 마이그레이션을 두 번 실행했다. 시청 전용 SQL의 재실행, 0 갱신, 기존 결제·채팅·좋아요 보존을 확인했다.
- main `947daca`를 합친 뒤 백엔드 테스트 176개, 프론트 테스트 88개와 빌드, Ruff 및 셸 구문 검사를 통과했다. 이때 Spark 테스트는 Java 환경이 없어 다시 실행하지 못했다. 아래 Spark 결과는 합치기 전 기록이다.
- 방송별 표와 `방송 통계` 탭([047](../047-admin-realtime-broadcast-stats/PLAN.md))은 같은 컬럼 목록을 쓰므로 탭에도 누적 시청 수가 표시된다. 실제 화면은 확인하지 않았다.
- Spark 4.1.4 로컬에서 중복, 시험 기록, 삭제 이벤트, 종료 이후 이벤트, 미종료 방송 제외 및 KST 자정 경계의 일별 1건씩을 확인했다.
- Windows Hadoop 네이티브 라이브러리가 없어 통합 Parquet 공개 및 재적재 회귀 검증은 완료하지 못했다. 운영 Kafka 구독과 체크포인트는 격리 YARN에서 확인해야 한다.
- 운영 DB 적용은 보류한다. Admin API가 `watch_count`를 조회하므로 `008_admin_analytics_watches.sql`을 적용하기 전에 배포하면 통계 조회가 실패한다. 상품 조회는 운영 CDC 발행이 확인되어([044-user-product-view-cdc](../044-user-product-view-cdc/REVIEW.md)) 2단계에서 연결한다. 전환율은 집계 대상 범위를 맞춘 후 표시한다.

## 2단계 — 상품 조회

- Bronze 구독에 `enshora.catalog.product-view.v2`를 추가했다. Silver에서 `view_id` 중복을 제거하고 종료 방송·조회일(KST)별 `product_view_count`를 집계한다. 다시보기 조회도 포함한다.
- 운영 토픽 3건의 형식을 읽기 전용으로 확인했다. `created_at`은 UTC 마이크로초이며 User DB의 원본 시각과 같은 UTC 기준이다. 3건 모두 클립 또는 상시 반복 라이브 조회로, 현재 규칙의 집계 대상은 0건이다.
- Spark 4.1.4 로컬에서 Parquet 저장만 대체해 중복, KST 자정 경계, 종료 이후 조회, 미종료 방송 제외, 시청만 있는 날과 조회만 있는 날, 같은 날에 한 행으로 집계되는 동작을 확인했다. 적재 모드 4종의 SQL 컬럼과 바인딩 순서가 일치한다.
- 임시 MariaDB 13.0에서 008·009를 두 번 적용한 스키마가 신규 DDL과 일치함을 확인했다. 재실행, NULL 보존, 0 갱신, 기존 지표 보존도 확인했다.
- 작업 PC의 Java 25에서 Hadoop 파일 기능을 지원하지 않아 `test_unified_gold.py`, `check_likes.py`, `test_chat_medallion.py`를 실행하지 못했다. gw-01 격리 YARN에서 확인해야 한다.
- 운영 적용 순서는 008·009 → Admin API·프론트 → Spark다. 두 토픽을 함께 추가하면 Bronze는 한 번만 재시작하면 된다.
- main `037007b`를 합친 뒤 백엔드 테스트 176개, 프론트 테스트 98개와 빌드, Ruff, `check_gold.py`를 통과했다. 로그인한 관리자 화면은 확인하지 않았다.
