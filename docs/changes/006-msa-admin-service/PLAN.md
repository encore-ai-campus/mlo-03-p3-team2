# MSA 전환 1차: Admin 서비스 API 선분리 및 DB 후분리 — PLAN

- 위험도: R3 | 담당: 이자연 (`backend/admin/`, `:8100`) | 상태: 초안
- 전환 순서: **1차 선행** (`004`·`005`·`006` 완료 후 `007-msa-user-service` 진행)
- 참고 가이드: [MSA-MIGRATION-GUIDE.md](../MSA-MIGRATION-GUIDE.md) · [docs/kafka/admin.md](../../kafka/admin.md) · [issue-119-admin-product-integration](../issue-119-admin-product-integration/PLAN.md) · [SPEC.md](../../../SPEC.md)

## 1. 목적과 범위
- 목적: `backend/user/` 원본을 유지한 채 `backend/admin/`에 독립 FastAPI(`/api/admin`, `/api/admin/*`)를 먼저 구축(Phase 1)하고, 이후 `enshora_admin` DB 분리와 Kafka 실시간 대시보드(Eventual Consistency)로 전환(Phase 2)한다.
- 제외 범위: `backend/user/` 코드 수정, `user` 코드 Python `import`, 관리자 서비스에서 타 서비스 원본 테이블 직접 쓰기(`products`·`broadcasts` 수정은 소유 서비스 인증 API 경유), `admin` 집계 테이블의 CDC 재발행(무한 루프 방지).

## 2. 변경 계약 · 인수 조건 (AC)
- Phase 1 (공유 DB `enshora` 조회 + 독립 인증): 기존 프론트엔드 호환 경로 `POST /api/admin`(로그인), `POST /api/admin/signup`, `GET /api/admin/me`와 `GET /api/admin/dashboard`, `GET /api/admin/{products,broadcasts,orders}` 조회 API 구축. 관리자 인증은 일반 회원(`users`)과 분리된 독립 인증 정책(`admin_accounts`, 가입키·역할 검증) 적용.
- Phase 2 (DB 분리 + Eventual Consistency): `enshora_admin`에 `admin_accounts`, `admin_audit_logs`, 실시간 집계 테이블 배치. Kafka `enshora-admin-realtime-v1` 그룹으로 `enshora.live.{broadcast,chat,like,viewer}.v1` 및 `enshora.commerce.{order,order-item}.v1` 토픽을 구독해 5초 이내 대시보드 집계 반영(Spark/HDFS 이력 통계와 연동). 관리자 권한 검증은 강한 일관성, 대시보드 지표는 최종적 일관성 적용.
- AC-01: `backend/admin/` 단독 기동(`:8100`) 및 관리자 로그인·가입·조회 API 테스트 통과.
- AC-02: HAProxy `/api/admin`·`/api/admin/*` 라우팅 활성화 후 기존 이용자 `/api/*` 무영향 확인.
- AC-03: Phase 2에서 중복 이벤트 재수신 시 매출·채팅·좋아요 집계가 중복 누적(`+1`)되지 않도록 멱등 집계 검증.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일: `backend/admin/{main.py,application.py,config.py,db.py,requirements.txt,.env.example}`, `backend/admin/{auth,dashboard}/`, `backend/admin/tests/`, `infra/haproxy/haproxy.cfg` (검증 완료 후), `SPEC.md`
- 검증 명령 (`backend/`):
  - `python -m ruff format --check user admin video live`
  - `python -m ruff check user admin video live`
  - `python -m pytest admin/tests -q` 및 `python -m pytest user/tests -q`
- 위험 / 복구 (R3):
  - 데이터 호환성: `users` 민감정보(`password_hash` 등) 직접 접근·CDC 제외. `admin_accounts`·집계 테이블은 신규 전용 테이블로 기존 16테이블 무영향.
  - 롤백: HAProxy `/api/admin*` ACL 비활성화(기존 `user`에는 관리자 API 미구현이므로 신규 경로 차단 또는 이전 `admin` 배포본 복구)로 원복. Phase 2 집계 테이블은 Kafka 리플레이 또는 Spark 이력 재적재로 복구 가능.
