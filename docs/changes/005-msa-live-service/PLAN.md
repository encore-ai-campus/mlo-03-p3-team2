# MSA 전환 1차: Live 서비스 API 선분리 및 DB 후분리 — PLAN

- 위험도: R3 | 담당: 이세훈 (`backend/live/`, `:8000` on `.164`) | 상태: 초안
- 전환 순서: **1차 선행** (`004`·`005`·`006` 완료 후 `007-msa-user-service` 진행)
- 참고 가이드: [MSA-MIGRATION-GUIDE.md](../MSA-MIGRATION-GUIDE.md) · [docs/kafka/live.md](../../kafka/live.md) · [SPEC.md](../../../SPEC.md)

## 1. 목적과 범위
- 목적: `backend/user/` 원본과 기존 `enshora` DB 연결을 유지한 채 `backend/live/`에 독립 FastAPI(`/api/live/*`)를 먼저 구축(Phase 1)하고, 쓰기 소유권을 순차 인계한 뒤 `enshora_live` DB 분리와 Kafka 최종적 일관성으로 전환(Phase 2)한다.
- 제외 범위: `backend/user/` 직접 수정, `user` 코드 Python `import`, 소유권 인계 전 `user`와 동일 테이블 동시 쓰기, 승인 없는 운영 DB 변경.

## 2. 변경 계약 · 인수 조건 (AC)
- Phase 1 (공유 DB `enshora` + 쓰기 순차 인계): `GET /api/live/broadcasts`, `GET /api/live/broadcasts/search`(기존 `user` 경로 이관), `GET /api/live/broadcasts/{route_key}`, `POST /api/live/broadcasts/{route_key}/likes`, `GET/POST/WS /api/live/broadcasts/{route_key}/chat`, `/api/live/studio/*`. 사용자 JWT는 공유 시크릿으로 `live` 내부에서 독립 검증.
- 주의(기존 경로 보호): `GET /api/live/broadcasts/search`는 현재 프론트엔드가 `user`로 호출 중이므로, `live` 검색 API 검증 전까지 HAProxy에서 `!legacy_search`로 보호한다.
- Phase 2 (DB 분리 + Eventual Consistency): `enshora_live`로 6개 테이블(`broadcasts`, `broadcast_tags`, `broadcast_products`, `broadcast_likes`, `chat_messages`, `studio_sessions`) 분리. 상품 정보는 `enshora.catalog.product.v1` 구독(`enshora-live-product-catalog-v1`)으로 `product_catalog` 로컬 조회본에 멱등 UPSERT. 송출 시작·종료는 강한 일관성, 시청자·연결 상품은 최종적 일관성 적용.
- AC-01: `backend/live/` 단독 기동 및 방송 조회·검색·좋아요·채팅·스튜디오 API 테스트 통과.
- AC-02: 쓰기 인계 시 HAProxy 라우팅으로만 전환해 `broadcast_likes`·`chat_messages`·`studio_sessions` 단일 쓰기 원칙 준수(크롤러 `broadcast_products` 쓰기 경로도 API 전환 대상에 포함).
- AC-03: Phase 2에서 `product_catalog` 중복·삭제(Tombstone) 이벤트 멱등 반영 및 DB 커밋 후 오프셋 커밋 검증.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일: `backend/live/{main.py,application.py,config.py,db.py,requirements.txt,.env.example}`, `backend/live/{auth,broadcast,chat,studio}/`, `backend/live/tests/`, `scripts/crawlers/storage.py` (쓰기 전환 시), `infra/haproxy/haproxy.cfg` (검증 완료 후), `SPEC.md`
- 검증 명령 (`backend/` 및 루트):
  - `python -m ruff format --check user admin video live` / `python -m ruff check user admin video live`
  - `python -m pytest live/tests -q` / `python -m pytest user/tests -q`
  - 크롤러 수정 시(루트): `python -m ruff format --check scripts/crawlers` / `python -m ruff check scripts/crawlers` / `python -m pytest scripts/crawlers/tests -q`
- 위험 / 복구 (R3):
  - 데이터 호환성: `broadcasts.id` 등 기존 PK 보존, Debezium `ByLogicalTableRouter`(`key.enforce.uniqueness=false`) 유지. Phase 2 DB 분리 시 타 서비스 FK(`broadcast_products.product_id`, `broadcasts.channel_id` 등)는 논리 ID 참조 + 로컬 조회본으로 대체.
  - 롤백: HAProxy에서 기존 호환 경로(`/api/broadcasts/*`, `/api/studio/*`, `/api/live/broadcasts/search`)를 `user`로 복구하고, 신규 `/api/live/*` 경로는 이전 `live` 배포본 복구 또는 비활성화. Phase 2 신규 DB 쓰기 시작 이후에는 역동기화 검증 후 복귀.
