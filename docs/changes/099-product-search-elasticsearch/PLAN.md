# 099 — 상품 검색 Elasticsearch 전환

- 위험도 R3(색인 매핑 변경·운영 검색 전환) · 담당 전희정 · 1단계 운영 적용 완료 · 2단계 구현·격리 검증 완료, 운영 활성화 대기
- 기존 [검색 부하 테스트](../../evidence/search/api-benchmark.md)를 도입 근거로 사용한다. 이번 작업에서는 부하 테스트를 다시 실행하지 않는다.

## 1. 범위와 API 계약

- `GET /api/products/search`의 검색 후보와 전체 건수를 기존 CDC 인덱스 `enshora.catalog.product.v2`에서 조회한다.
- `q`·`category`·`after_id`·`limit`·`offset`의 입력 검증과 기본값, `items`·`total_count`·`next_after_id` 및 상품 필드를 유지한다.
- 상품명 부분 일치(`name.keyword`), 검색어 양끝 공백 처리, 카테고리 코드 필터, 상품 ID 오름차순을 유지한다.
- `total_count`는 커서와 오프셋 적용 전 전체 일치 건수다. 목록에는 `id > after_id`를 먼저 적용하고 `offset`만큼 건너뛴 뒤 기존 `limit + 1` 규칙으로 다음 커서를 계산한다.
- 변경 범위는 상품 색인의 `name.nori` 추가·재색인과 상품 검색 조회 엔진이다. 기존 프론트 화면, 상품 목록·상세, 장바구니·결제, Live 방송 검색, DB 스키마와 CDC 쓰기 경로를 유지한다.

## 2. 1단계 — `name.nori` 추가·재색인·검증
- 격리 색인에서 먼저 검증한다. 운영 `enshora.catalog.product.v2`의 Nori 플러그인과 `name`·`name.keyword` 매핑을 확인한 뒤, 색인을 연 상태에서 `name.nori`(`text`, `analyzer: nori`)만 추가한다. 같은 설정을 `backend/user/sync/product-es-index.example.json`에 반영한다. [Elastic 다중 필드 문서](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/multi-fields)
- `_update_by_query`는 문서 버전을 올려 다음 Kafka 수정·삭제와 충돌하므로 사용 범위에서 제외한다. 운영 재색인 시작 전에 전희정에게 알리고, 상품 ES Sink를 일시 정지해 쓰기가 끝난 것을 확인한다. Debezium과 Kafka는 계속 가동한다. [Confluent Sink 버전 관리](https://docs.confluent.io/kafka-connectors/elasticsearch/current/configuration_options.html)
- 같은 색인에서 문서 ID·`_source`·`_version`을 읽고 동일 내용과 버전을 `external_gte`로 제한된 배치에 다시 쓴다. 다른 쓰기가 감지되거나 오류·지연이 합의 기준을 넘으면 중단한다. 성공·중단 모두 재색인 쓰기를 종료한 뒤 Sink를 재개하고 기존 오프셋부터 따라잡는지 확인한다.
- AC-01. 격리 Kafka와 운영과 같은 버전의 실제 Sink로 재색인 직후 연속 오프셋의 수정·삭제를 검증한다. 운영에서는 `name.nori` 반영, 재색인 전후 문서 버전, DB·ES 상품 건수와 표본, 양쪽 파티션의 Sink 지연을 확인한 뒤 검색 API 전환에 착수한다.
- 격리 검증 완료. Kafka Connect 4.4.0·Confluent ES Sink 16.0.1·ES 9.6.0에서 문서 4건의 원본·버전과 부분 일치를 유지했다. 재개 후 두 파티션의 오프셋 2에서 상품 수정·삭제가 반영됐고, 신규 상품의 `name.nori`와 Debezium 형식 삭제 메시지·삭제표시도 확인했다. 검증용 메시지는 격리 Kafka에 직접 발행했다.

## 3. 2단계 — 기존 API의 조회 엔진 전환
- 기존 User HTTP 클라이언트 의존성으로 ES 조회를 구현한다. 검색 백엔드 설정의 기본값은 `mariadb`로 두고 ES 주소·인덱스·TLS·읽기 전용 자격 증명 설정을 `backend/user/.env.example`에 설명한다.
- 실제 인덱스의 `id`·`category_id`·`name.keyword` 매핑을 확인한다. 카테고리 코드는 기존 DB의 `categories`에서 ID로 변환한다. 미등록 코드는 기존처럼 0건을 반환한다.
- 완성형 한글 검색어는 기존 `name.keyword`로 `wildcard` 부분 검색한다. 내부 공백, 영문·숫자·악센트, 자모, `%`·`_`·역슬래시 등 MariaDB `LIKE`와 동등성을 확인하지 않은 검색어는 기존 SQL로 처리한다. [Elastic wildcard 문서](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-wildcard-query)
- ES 목록과 정확한 전체 건수는 같은 조회 시점을 기준으로 구한다. `offset`이 전체 건수 이상이면 빈 페이지를 반환하고, 그 외 ES 조회 창을 넘는 요청은 기존 SQL로 처리한다. [Elastic 검색 문서](https://www.elastic.co/docs/solutions/search/the-search-api) · [페이지 이동 문서](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- ES가 고른 상품 ID를 한 번에 MariaDB에서 조회해 최신 가격·재고와 `broadcast_key`를 채우고 ES의 ID 순서를 유지한다. 결과 상품이 삭제됐거나 이름·카테고리가 색인과 다르면 해당 요청 전체를 기존 SQL로 재조회한다.
- ES 타임아웃·접속 실패·부분 응답·잘못된 응답은 빈 검색 결과로 처리하지 않고 기존 SQL로 전환한다. ES 재시도 없이 전환 사유와 횟수를 기록한다.

- AC-02. 동일한 데이터에서 부분어·복합어, 대소문자·특수문자, 카테고리·미등록 코드, 빈 검색 결과의 상품 ID와 순서·건수·응답 필드가 일치한다. API는 부분 일치에 `name.keyword`를 사용한다.
- AC-03. `offset`·`after_id` 단독 및 조합, 페이지 끝, 큰 `offset`, ES 조회 창 경계에서 `items`·`total_count`·`next_after_id`와 기존 입력 오류 응답이 일치한다.
- AC-04. 격리 환경에서 상품 추가·이름/카테고리 변경·삭제의 색인 반영, 재고·가격과 방송 연결 변경의 응답 반영, ES 실패 시 SQL 응답을 확인한다.
- `backend/`에서 AGENTS.md 5장의 Ruff 포맷·린트와 User·Admin·Video·Live pytest를 실행한다. API에서 카테고리 필터를 확인하고 기존 검색 화면에서 상품 1·2페이지와 빈 결과를 확인한다.

## 4. 배포와 롤백

- 조경호와 운영 작업 시간·중단 기준·색인 반영 지연 허용 범위를 합의하고 이자연과 기존 검색 화면을 검증한다. 검색 조회·설정·회귀 테스트는 `backend/user/`에서 수정하고 전환 결과를 `SPEC.md`에 반영한다.
- User 비활성 슬롯에서 ES 조회 성공과 인수 조건을 확인한 뒤 트래픽을 전환한다. 전환 후 검색 오류·SQL 대체 건수·Sink 지연을 관찰한다. [User 배포 절차](../../../infra/jenkins/README.md)
- 재색인을 중단하면 Sink를 재개하고 지연 해소를 확인한다. 검색 API는 MariaDB를 계속 사용한다. API 전환 후 결과 불일치나 ES 장애가 지속되면 직전 슬롯으로 복귀하거나 검색 설정을 `mariadb`로 바꿔 순차 배포한다.
- 구현 후 검증 결과·운영 활성화 조건·롤백 확인 결과를 같은 폴더의 `REVIEW.md`에 기록한다.
