# MSA 전환 2차(최종): User 서비스 원본 정리 및 DB 분리 — PLAN

- 위험도: R3 | 담당: 전희정 (`backend/user/`, `:8000`) | 상태: 초안 (선행 대기)
- 전환 순서: **최종 단계** — `004(video)` · `005(live)` · `006(admin)` 완료 및 라우팅 검증 후 착수
- 참고 가이드: [MSA-MIGRATION-GUIDE.md](../MSA-MIGRATION-GUIDE.md) · [docs/kafka/user.md](../../kafka/user.md) · [SPEC.md](../../../SPEC.md)

## 1. 목적과 범위
- 목적: 3개 신규 서비스(`video`·`live`·`admin`)가 독립 운영에 안착한 뒤, `backend/user/`에서 이관 완료된 방송·채팅·스튜디오 책임을 정리하고 `enshora_user` 논리 DB 분리 및 Kafka 최종적 일관성 조회본으로 전환한다.
- 제외 범위: `004`·`005`·`006` 완료 전 `backend/user/` 기존 29개 API 삭제, 주문 확정 가격의 비동기화(주문 금액·재고 검증은 반드시 `enshora_user` 트랜잭션 강한 일관성 유지), `users`·`carts`·`cart_items`·`popular_keywords` CDC 발행.

## 2. 변경 계약 · 인수 조건 (AC)
- Phase 1 (대기 중 유지·준비): 기존 29개 `/api/*` 경로 및 `enshora` DB 연결 무변경 유지. 선행 준비로 크롤러(`scripts/crawlers/storage.py`)의 `products` 직접 쓰기를 `user` API로 전환할 계약 정리.
- Phase 2 (DB 분리 + Eventual Consistency): `enshora_user`로 10개 테이블(`users`, `categories`, `channels`, `channel_follows`, `products`, `popular_keywords`, `carts`, `cart_items`, `orders`, `order_items`) 분리. 타 서비스 데이터는 `enshora-user-broadcast-catalog-v1` 그룹으로 `enshora.live.broadcast.v1`·`enshora.live.broadcast-product.v1`·`enshora.video.asset.v1`을 구독해 로컬 조회본(`broadcast_catalog`, `video_catalog`)에 멱등 UPSERT(DB 커밋 후 오프셋 커밋). 상품 상세(MongoDB)·검색(ES)은 기존 Kafka Connect Sink 유지.
- AC-01: 기존 회원·카탈로그·상품·장바구니·주문 API 계약 유지 및 주문 확정 시 `enshora_user` 원본 가격 재검증 테스트 통과.
- AC-02: 크롤러 회귀 테스트(`scripts/crawlers/tests`) 및 `backend/user/tests` 전체 통과.
- AC-03: `enshora_user` 분리 후 기존 `products.id`·`orders.id` PK 보존 및 Debezium `enshora.catalog.product.v1` → MongoDB/ES Sink 정상 동기화 확인.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일: `backend/user/{application.py,config.py,db.py,.env.example}`, `backend/user/{product,commerce,catalog}/`, `backend/user/sql/`, `backend/user/tests/`, `scripts/crawlers/storage.py`, `SPEC.md`
- 검증 명령 (`backend/` 및 루트):
  - `python -m ruff format --check user admin video live` / `python -m ruff check user admin video live` / `python -m pytest user/tests -q`
  - 크롤러 수정 시(루트): `python -m ruff format --check scripts/crawlers` / `python -m ruff check scripts/crawlers` / `python -m pytest scripts/crawlers/tests -q`
- 위험 / 복구 (R3):
  - 데이터 호환성: `enshora` → `enshora_user` 이관 시 기존 PK·건수·체크섬 대조 필수. Phase 2 DB 분리 시 타 서비스 FK(`order_items.source_broadcast_id` 등)는 논리 ID 참조로 전환하고, `key.enforce.uniqueness=false`로 Kafka 메시지 키 호환 유지.
  - 롤백: `DATABASE_URL`을 기존 `enshora`로 원복 및 Blue/Green 이전 슬롯 전환. 신규 DB 쓰기 시작 이후에는 역동기화 검증 후 복귀(운영 데이터 전환은 R4 별도 승인).
