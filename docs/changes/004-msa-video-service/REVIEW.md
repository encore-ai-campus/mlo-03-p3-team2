# MSA 전환 1차: Video 서비스 API 선분리 및 DB 후분리 — REVIEW

- 관련 PLAN: [PLAN.md](PLAN.md) | 브랜치: `feat/video-api-phase1`

## 1. 검증 결과 (Phase 1 API 선분리 + Phase 2 `enshora_video` DB 분리 · Eventual Consistency)
- 코드 정적·단위 검증 (`backend/`):
  - `python -m ruff format --check user admin video live` → 통과 (59 files already formatted)
  - `python -m ruff check user admin video live` → 통과 (`All checks passed!`)
  - `python -m pytest video/tests -q` → 통과 (`43 passed`: 6개 API + `broadcast_catalog` 멱등/역전방지/삭제/Tombstone 동기화)
  - `python -m pytest user/tests -q` → 통과 (`10 passed`, 원본 회귀 없음)
  - `user.*` 모듈 import 0건 확인
- 실 인프라 E2E 검증 (`db-01` `192.168.0.169` + `kafka-01` `192.168.0.180`):
  - `db-01`: `enshora_video` DB 생성 + `team@%` 권한 부여 + `backend/video/sql/001_schema.sql`(`video_assets`, `broadcast_catalog`) 적용 완료
  - `kafka-01`: 전용 Debezium 커넥터 `enshora-video-mariadb-source`(`RUNNING`) 등록 → `enshora_video.video_assets` → `enshora.video.asset.v1` (`key.enforce.uniqueness=false`)
  - E2E 확인: `POST /api/video/assets`(201) → `GET /api/video/assets/{id}`(200) · `GET /api/video/clips`(200) → `enshora.video.asset.v1` CDC 이벤트(`op=c`) 수신 확인 후 테스트 행 정리 완료
- AC 충족 여부: **AC-01(완료)**, **AC-03(완료)**, AC-02(HAProxy `/api/video/*` 라우팅 활성화 후속)

## 2. 리뷰 · 보완 내역
- `backend/user/` 원본 코드·기존 `enshora` DB·기존 `enshora-mariadb-source` 커넥터 무변경 유지.
- `backend/video/.env`는 `backend/user/.env`와 독립 관리(Blue `fastapi-01` / Green `fastapi-02` + 원격 DB VM `db-01`).
- `enshora_video` 단독 조회 전환에 따라 로컬 조회본에 없는 `like_count`는 `0`, `channel_name`/`category_name`은 `null`로 반환.

## 3. 남은 과제 · 공유 사항
- `backend/live/`(이세훈)·`backend/admin/`(이자연) 구현 시 `backend/video/`(`sql/`, `asset/`, `sync/`, `tests/`)를 그대로 기준 템플릿으로 활용 가능.
- 후속: `backend/video/.env`의 `DB_NAME=enshora_video` 전환 + `fastapi-01`/`02` 배포 후 `infra/haproxy/haproxy.cfg` `/api/video/*` 라우팅 활성화(AC-02).
