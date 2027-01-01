# 크롤러 로컬 초기 적재 정가·할인율 반영 — PLAN

- R2 · 담당 전희정 · 구현 승인 완료
- [078 로컬 초기 적재](../078-crawler-initial-load/PLAN.md)를 확장해 컬리·CJ더마켓·오아시스의 할인 정보를 신규 상품에 반영한다.

## 수집과 가격 기준

- 세 수집처에서 같은 상품의 일반 판매가·할인 전 정가·표시 할인율을 가격 영역에서 구분해 읽는다. 쿠폰·회원 전용·최대 할인 문구는 제외한다.
- 정가가 판매가보다 높고 일반 할인율이 1~100% 정수로 표시되면 정가를 `list_price`, 할인율을 `discount_rate`에 저장한다.
- 표시 할인율이 없거나 유효하지 않은 경우와 정가를 확인할 수 없는 경우에는 판매가를 `list_price`에 저장하고 `discount_rate`는 `0`으로 둔다.
- Enshora 판매가는 기존 백엔드 계산식의 10원 단위 반올림을 따른다. 검증 중 원본 판매가와 차이가 나는 사례는 `REVIEW.md`에 기록한다.

## 로컬 저장

- `--local` 미리보기에서 저장 예정 정가와 할인율을 표시한다.
- `--local --apply`의 기존 바인딩 Raw SQL `INSERT`에 `discount_rate`를 추가해 `products.list_price`, `products.discount_rate`에 저장한다.
- 기존 상품 키는 건너뛴다. 재고·분류·이미지 처리와 CLI 옵션은 078 실행 계약을 따른다.
- 가격 정보는 로컬 경로에서만 사용한다. 자동 수집 User API payload와 DB 스키마는 현행 계약을 따른다.

## 검증

- 수집처별 할인 상품과 일반 상품을 확인하고, 표시 할인율 누락과 정가 누락 시 저장값을 검증한다.
- 격리 DB에서 신규 상품의 정가·할인율·재고와 중복 실행 시 기존 행을 확인한다. 자동 수집 payload 회귀도 확인한다.
- `python -m ruff format --check scripts/crawlers`
- `python -m ruff check scripts/crawlers`
- `python -m pytest scripts/crawlers/tests -q`
- 운영 DB·MinIO 쓰기는 별도 승인 범위로 둔다. 이번 검증은 격리 환경에서 진행한다.
