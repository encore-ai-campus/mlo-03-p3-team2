# 크롤러 식품 카테고리 전환 — PLAN

- 위험도 R3 · 담당 전희정 · 상태 작업자 승인 완료
- 기준은 `main`의 [User 상품 카테고리 계약](../027-user-product-category/PLAN.md)과 [#230 식품 카테고리 설계 2·6장](https://github.com/encore-ai-campus/mlo-03-p3-team2/blob/577fe140c469679278e9b0c053345485bd11f28f/docs/changes/023-product-category/PLAN.md)이다.
- 변경 전 크롤러는 수집처 분류 코드로 Live 방송을 찾는다. User 배치에는 상품 카테고리가 없고 신규 상품의 `products.category_id`는 NULL로 저장된다.

## 수집 및 저장 계약

- 분류 코드는 `produce`, `meat`, `seafood`, `ready-meal`, `side-dish`, `noodle-sauce`, `snack-bakery`, `dairy`, `drink`, `health`를 사용한다.
- 컬리·CJ더마켓·오아시스의 분류표는 #230을 따른다. CJ `0047`·`0048`과 오아시스 `7`만 상품명 규칙으로 나눈다. 분류할 수 없는 상품은 저장하지 않고 수집처·상품번호·분류 코드를 로그에 남긴다.
- 컬리 주류 `722`·`251`와 이유식 `919008`, CJ 이유식 `0061`과 선물세트 `0062`는 수집 대상에서 뺀다.
- 신규 User 상품 배치는 `source`와 상품별 `source_id`, `name`, `list_price`, `category_code`, `image_url`을 받는다. User가 `categories.code`를 원본 DB에서 조회해 `category_id`를 채운다. 모르는 코드는 `422 INVALID_CATEGORY`를 반환한다.
- `categories` 조회와 상품 저장에는 기존 `Connection`·`text()`와 바인딩을 사용한다. SQL은 저장소 정렬 규칙에 맞춰 짧게 작성한다.
- 상품 키는 `수집처:상품번호`로 저장한다. 재수집은 같은 상품 ID에서 이름·가격·이미지를 갱신하고 기존 재고·할인·배송 설정을 유지한다. 기존 분류가 비어 있으면 채우고 관리자 분류는 보존한다.
- 기존 상품 확인과 이미지 갱신도 같은 키로 User API에서 처리한다. 일반 크롤러 적재에서 Live 방송 조회·연결을 제거한다. 운영자가 방송에 추가할 때는 기존 관리자 연결 API를 사용한다.
- 이미지가 없는 상품은 건너뛴다. 이용 조건을 확인한 원본 이미지는 내려받아 기존 MinIO `enshora-media` 버킷의 `products/crawler/파일명`에 업로드한다.
- 업로드에 성공하면 User API에 `/media/products/crawler/파일명`을 보내 기존 `products.image_url`에 그대로 저장한다. 신규 상품 적재와 이미지 갱신 API의 이미지 검증에 이 경로 형식을 반영한다. 조회는 [기존 Nginx 경로](../../../infra/nginx/sites-available/default)를 사용하고 기존 상품의 이미지 주소는 일괄 변경하지 않는다.
- `--copies`는 같은 분류표를 사용해 격리 테스트 DB에 상품을 복제한다. `--dry-run`은 저장 없이 분류·제외 건수를 확인한다.

## 호환성과 검증

- 기존 상품 키와 방송 연결은 보존한다. 새 키와 같은 상품이 있는지 수집처·상품번호로 읽기 전용 대조하며, 중복이 있으면 유지할 상품 ID와 연결 정리 방식을 승인받은 뒤 운영 전환한다.
- 전환 전에 스케줄러를 멈추고 기존 작업 파일의 미완료 배치를 구버전으로 처리해 빈 상태를 확인한다. User API를 먼저 맞춘 뒤 새 크롤러를 적용한다. 문제가 생기면 스케줄러를 다시 멈추고 양쪽을 호환 버전으로 되돌린다. 저장한 상품과 작업 파일은 보존한다. 구·신버전은 작업 파일에서 서로 다른 배치 테이블을 사용한다.
- AC-01 세 수집처에서 고정·혼합·제외 분류를 검증하고, 적재한 상품이 `GET /api/products?category=...`와 상세 응답에 올바르게 나타난다.
- AC-02 같은 상품번호를 재수집해도 ID가 유지되고, 이미지 단독 갱신 시 분류·가격이 유지되며 크롤러가 Live API를 호출하지 않는다.
- AC-03 격리 환경에서 `enshora-media/products/crawler/파일명` 업로드, `products.image_url`의 `/media/products/crawler/파일명` 저장, 브라우저 이미지 조회와 User 상품 CDC를 확인한다. 관리자 화면에서 수집 상품을 방송에 연결한다.
- 수정 범위는 `scripts/crawlers/`, `backend/user/product/`, 관련 테스트와 `SPEC.md`다. `AGENTS.md` 5장의 크롤러·백엔드 검증과 격리 MariaDB 적재를 실행하고 결과를 `REVIEW.md`에 남긴다.
