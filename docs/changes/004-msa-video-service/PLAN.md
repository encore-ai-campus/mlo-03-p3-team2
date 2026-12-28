# MSA 전환 1차: Video 서비스 API 선분리 및 DB 후분리 — PLAN

- 위험도: R3 | 담당: 조경호 (`backend/video/`, `:8200`) | 상태: Phase 1·2 구현 및 E2E 검증 완료 (HAProxy 전환 대기)
- 전환 순서: **1차 선행 파일럿** (`004`·`005`·`006` 완료 후 `007-msa-user-service` 진행)
- 참고 가이드: [docs/kafka/video.md](../../kafka/video.md) · [SPEC.md](../../../SPEC.md)

## 1. 목적과 범위
- 목적: `backend/user/` 원본과 기존 `enshora` DB 연결을 그대로 둔 채 `backend/video/`에 독립 FastAPI(`/api/video/*`)를 먼저 구축(Phase 1)하고, 이후 `enshora_video` DB 분리와 Kafka 기반 최종적 일관성(Eventual Consistency)으로 전환(Phase 2)한다.
- 제외 범위: `backend/user/` 코드 수정, `user` 모듈 Python 직접 `import`, Phase 1에서의 DB 스키마 변경·운영 HAProxy 사전 전환.

## 2. 변경 계약 · 인수 조건 (AC)
- Phase 1 (공유 DB `enshora` 조회 전용): `GET /api/video/clips`, `GET /api/video/clips/{route_key}`, `GET /api/video/replays`, `GET /api/video/replays/{route_key}` (기존 `broadcasts` 테이블 `broadcast_type IN ('clip','replay')` 조회, 독립 `.venv`·`db.py`·`config.py` 구성).
- Phase 2 (DB 분리 + Eventual Consistency): `enshora_video`에 `video_assets`(단일 쓰기, `POST /api/video/assets`, `GET /api/video/assets/{asset_id}`)와 `broadcast_catalog` 로컬 조회본 구축. `enshora.live.broadcast.v1` 구독(`enshora-video-broadcast-catalog-v1`, `(source_partition, source_offset)` 멱등 UPSERT·DB 커밋 후 오프셋 커밋), `enshora.video.asset.v1` 발행.
- AC-01: `backend/user/` 변경 없이 `backend/video/` 단독 기동(`:8200`) 및 4개 조회 API·테스트 통과.
- AC-02: HAProxy `/api/video/*` 라우팅 활성화 후 기존 `/api/*` 트래픽 무영향 확인.
- AC-03: Phase 2 전환 시 `broadcast_catalog` 중복·삭제(Tombstone) 이벤트가 멱등 처리되고 `video_assets` PK 호환 유지.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일: `backend/video/{main.py,application.py,config.py,db.py,requirements.txt,.env.example}`, `backend/video/asset/{router.py,repository.py,schemas.py}`, `backend/video/tests/`, `infra/haproxy/haproxy.cfg` (검증 완료 후), `SPEC.md`
- 검증 명령 (`backend/`):
  - `python -m ruff format --check user admin video live`
  - `python -m ruff check user admin video live`
  - `python -m pytest video/tests -q` 및 `python -m pytest user/tests -q`
- 위험 / 복구 (R3):
  - 데이터 호환성: Phase 1은 읽기 전용이라 기존 16테이블 무영향. Phase 2는 기존 `broadcasts.id` PK 유지 및 Debezium `key.enforce.uniqueness=false` 전제 유지.
  - 롤백: HAProxy `/api/video/*` ACL 비활성화(기존 `user`에는 신규 엔드포인트가 없으므로 신규 경로 차단 또는 이전 `video` 배포본 복구)로 원복. Phase 2 이후에는 기존 `enshora` 스냅샷 보존 및 역동기화 검증 후 복귀.
