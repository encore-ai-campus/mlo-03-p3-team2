# 099 — 상품 검색 Elasticsearch 전환 검증

- 관련 [계획](PLAN.md) · 2027-01-02 KST · 1단계 운영 색인 적용 및 2단계 격리 검증 완료

## 1단계 운영 적용

- 기존 `enshora.catalog.product.v2`에 `name.nori`(`text`, `analyzer: nori`)를 추가했다. 운영 ES 9.6.0의 Nori 플러그인과 기존 `name.keyword` 매핑을 확인했다.
- 상품 ES Sink와 task의 일시 정지를 확인한 뒤, 최대 125건씩 `external_gte`로 기존 상품 문서를 다시 썼다. 문서별 `_source`와 `_version`이 전후 모두 일치했다.
- 재색인과 검증을 마친 뒤 같은 Sink를 재개했다. Debezium 소스는 작업 동안 가동했으며 Kafka 토픽·메시지·커넥터 설정과 오프셋은 그대로 유지했다.
- 운영 매핑을 `backend/user/sync/product-es-index.example.json`에 반영했다.

## 검증 결과

- 운영 문서 20,452건 재색인 및 버전 보존 확인. `name.nori` 누락은 0건이었다.
- 전후 MariaDB 상품 20,452건과 ES 문서 20,452건이 일치했다. 상품 표본 16건의 비교 필드 9개에서 차이는 0건이었다.
- 작업 후 Debezium 소스와 ES Sink가 `RUNNING`이었다. Kafka 파티션 0·1의 오프셋은 각각 17,233과 17,711이었고, 지연은 둘 다 0건이었다.
- 상품명 `사과` 조회에서 `name.nori`는 227건, `name.keyword` 부분 일치는 235건이었다. 기존 공개 상품 검색 API는 HTTP 200과 `total_count` 235를 반환했다.
- 격리 Kafka Connect 4.4.0·ES Sink 16.0.1·ES 9.6.0에서 재개 후 실제 Sink의 수정·삭제 반영을 검증했다. 운영 DB에는 확인용 수정·삭제를 넣지 않았다.
- 매핑 예시 JSON에서 `name.nori`만 추가된 것을 확인했고 `git diff --check`를 통과했다.

## 2단계 구현과 격리 검증

- `GET /api/products/search` 라우터는 상품 저장소를 직접 호출한다. 저장소는 ES HTTP 조회 모듈에서 `name.keyword` 검색 결과를 받아 최신 가격·재고·방송 연결을 MariaDB에서 읽는다. 프론트와 상품 목록·상세 API 코드는 유지했다.
- 완성형 한글 외 검색어, ES 조회 창 초과, ES 장애·부분 응답, 색인과 DB의 상품 정보 불일치는 기존 SQL로 처리한다. `PRODUCT_SEARCH_BACKEND` 기본값은 `mariadb`다.
- 격리 MariaDB 10.11.11과 ES 9.6.0에 같은 상품 17건을 넣어 API 응답 30개를 비교했다. 동일 부분어·필터·페이지·전체 건수, 가격·재고 변경, 색인에 남은 수정·삭제 상품, ES 조회 창·색인 장애를 검증했다. 실제 ES 응답은 성공 15회, 의도적으로 유발한 오류 2회였다.
- Ruff 포맷·린트와 `git diff --check`를 통과했다. pytest는 User 48건, Admin 71건, Video 58건, Live 77건을 통과했다. Admin·Live의 기존 SQLite 어댑터 사용 중단 경고가 있었다. 부하 테스트는 재실행하지 않았다.

## 남은 작업

- 운영 설정 활성화 전 비활성 슬롯에서 실제 ES 조회가 성공하는지 확인한다. CDC가 아직 받지 못한 새 상품·이름 변경은 ES 결과에 늦게 나타날 수 있으므로 운영 검색 전환 시 허용 지연과 롤백을 확인한다.
