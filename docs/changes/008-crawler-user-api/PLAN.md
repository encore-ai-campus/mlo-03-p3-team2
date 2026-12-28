# 크롤러 상품 저장의 User API 전환 — PLAN

- 위험도: R3 | 담당: 전희정 | 상태: 작업자 승인
- 범위: 컬리·CJ더마켓·오아시스의 상품 등록·갱신, 방송 연결, `--images-only` 쓰기를 공유 `enshora` DB에 연결된 User API로 옮긴다.
- 컬리의 기존 상품 확인, 이미지 갱신 대상 조회, 이미지 dry-run은 1차에 읽기 전용 DB 연결로 유지한다. 조회 API 전환, 공개 상품 API 변경, DB 분리는 별도 단계다.

## 변경 계약

- `POST /api/internal/crawler-product-batches` 본문은 `source`(`kurly|cjthemarket|oasis`), `broadcast_id`(양의 정수) 또는 `broadcast_key`(route_key) 중 하나, `items`(1~1000개)로 구성한다.
- 각 항목은 `source_id`, `name`(1~200자), `list_price`(0~4294967295 정수), 선택 `image_url`(HTTPS, 최대 2048자)을 받는다. 최종 상품 키는 50자 이내이며 요청 내 중복 원본 ID는 422로 거절한다.
- 서버가 방송을 조회해 실제 방송 ID, 채널, 썸네일을 정하고 `{source}:{broadcast_id}:{source_id}` 키로 저장한다. 기존 상품 ID·재고·할인율·배송 설정을 보존하며, 기존 이미지 처리 순서(수집 이미지 → 기존 이미지 → 방송 썸네일)를 유지한다.
- 신규 연결은 현재 최대 노출 순서 다음부터 요청 순서대로 추가한다. 첫 신규 값은 최소 1이며 기존 연결과 대표 상품(순서 0)을 보존한다. 공유 DB에서 방송 행을 잠그고 상품 저장과 연결을 요청당 한 트랜잭션으로 처리한다.
- `PATCH /api/internal/crawler-product-images`는 같은 수집처·방송 지정과 `items`(1~1000개, `source_id`와 필수 HTTPS `image_url`)를 받는다. 해당 방송에 연결된 기존 수집 상품의 이미지만 갱신하며 없는 항목은 건너뛴다.
- 성공은 커밋 후 200을 반환한다. 저장 응답은 `broadcast_id`와 요청 순서대로 `items[{source_id, product_id, display_order}]`, 이미지 응답은 `broadcast_id`, `matched_count`, `skipped_count`를 반환한다. 같은 요청을 재시도해도 상품이나 연결을 중복 생성하지 않는다.
- 오류는 토큰 누락·불일치 401, 방송 없음 404, 연결 순서 한도·무결성 충돌 409, 본문 검증 실패 422로 응답한다. 실패한 배치의 쓰기는 모두 롤백한다.
- API는 공개 인입에서 차단하고 내부 TLS 경로에서 크롤러 전용 Bearer 토큰을 검증한다. User에 `CRAWLER_API_TOKEN`, 크롤러에 `USER_API_BASE_URL`·`CRAWLER_API_TOKEN`을 설정한다. 토큰 미설정 시 쓰기를 차단하고 로그에 토큰을 남기지 않는다.

## 구현 순서 · 호환성 · 복구

1. User에 내부 라우터·스키마·저장 SQL을 추가한다. 기존 상품 쓰기 모델의 재고·할인 기본값으로 기존 행을 갱신하지 않도록 수집 필드만 갱신한다.
2. 크롤러에서 방송별로 최대 1000개씩 전송한다. 전체 적재 트랜잭션이 배치 단위로 바뀌므로 앞선 성공분은 유지하고, 타임아웃·429·5xx에는 같은 배치만 제한적으로 재시도한다. 재시도 소진이나 다른 4xx는 후속 배치를 중단하고 실패 배치와 확정 건수를 기록한다.
3. `--copies`는 격리된 테스트 DB에서만 기존 직접 적재 경로로 실행한다. 일반 적재와 `--images-only`를 API로 전환한 뒤 운영 크롤러 DB 계정에 필요한 SELECT 권한만 남긴다.
4. 전환·롤백 시 스케줄러를 멈추고 실행 중인 작업을 종료한 뒤 쓰기 경로 하나만 활성화한다. 공유 DB 단계의 롤백은 이전 크롤러와 승인된 쓰기 권한을 복원하고 내부 API 쓰기를 차단한다. 커밋된 상품·연결은 그대로 이어서 사용한다.
5. Live 분리 전 방송 연결 쓰기 인계와 실패 재시도를 [005 계획](../005-msa-live-service/PLAN.md)과 합의한다. User 상품 원본 저장과 분리 이후 방송 연결을 맡는 Live 작업을 각각 검증한 뒤 전환한다. 분리 뒤에는 공유 DB 직접 쓰기로 복귀하지 않는다.
- 변경 대상: `backend/user/product/`, `backend/user/{application.py,config.py,.env.example,tests/}`, `scripts/crawlers/`, `SPEC.md`. 내부 경로·권한 전환은 조경호, 방송 연결 인계와 동시 쓰기는 이세훈, 수집·관리자 상품 편집 필드가 겹치는 부분은 이자연과 공유한다.

## 인수 조건 · 검증

- AC-01: 3개 수집처와 방송 ID·키 입력을 검증한다. 기존 상품 ID·재고·할인과 대표 순서, 이미지 대체 규칙을 보존하고 재시도·동시 요청 후에도 중복 연결 없이 같은 상품을 조회한다.
- AC-02: 토큰 누락·오류와 공개 경로 쓰기를 차단한다. 방송 없음·잘못된 입력·중간 실패에서 배치 내 쓰기가 남지 않고, 이전 성공 배치는 재실행 후에도 중복되지 않는다.
- AC-03: `--images-only`는 이미지 외 필드·연결을 바꾸지 않는다. dry-run·컬리 기존 상품 건너뛰기·격리된 `--copies`를 확인한다. 테스트 MariaDB에서 기존 CDC 토픽과 MongoDB·Elasticsearch 반영을 확인한다.
- 검증: `backend/`에서 Ruff 포맷·린트 및 `python -m pytest user/tests -q`, 루트에서 `scripts/crawlers` Ruff 포맷·린트 및 `python -m pytest scripts/crawlers/tests -q`. MariaDB에서 잠금·롤백·CDC를 확인하고 결과는 구현 후 REVIEW에 남긴다.
