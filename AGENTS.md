# AGENTS.md — Enshora 개발 규칙 (저장소 헌법)

사람(총괄·초보 백엔드 2명·초보 기획/프론트 1명)과 AI 에이전트가 **항상 지켜야 하는 최소 핵심 규칙**입니다.
**초보자도 바로 읽고 고칠 수 있는 짧은 코드와 명확한 Raw SQL**을 최우선 기준으로 삼습니다.

---

## 1. 작업 시작과 문서 우선순위

1. **[AGENTS.md](AGENTS.md)** — 개발·검증·보안 규칙
2. **[INTENT.md](INTENT.md)** — 프로젝트 목적, 우선순위, 범위
3. **[SPEC.md](SPEC.md)** — `main` 구현 vs 목표 아키텍처, API·DB 계약
4. **[PLAN.md](PLAN.md)** — 팀 역할 분담과 작업 절차
5. **`docs/changes/<번호>-<작업명>/`** — 개별 작업 `PLAN.md`(구현 전) · `REVIEW.md`(구현 후)

- **역할 파악 (비차단)**: `git config user.name`/`user.email`을 [PLAN.md](PLAN.md)와 대조해 작업자를 파악하되 확인 때문에 작업을 멈추지 않습니다. 외부 리뷰어 대기 없이 자율 구현·배포하며, 다른 담당자 영역이나 공용 인프라와 겹치는 내용만 함께 안내합니다.
  - **기획·프론트·어드민(이자연)**: `INTENT.md`·AC 정리, `frontend/`·`backend/admin/` 구현, 타 백엔드와 계약 충돌 시 공유 사항 정리
  - **서비스·라이브 백엔드(전희정·이세훈)**: `docs/changes/`·구현·Raw SQL·검증 지원, 화면 연동(이자연)·공용 인프라 영향(조경호) 공유
  - **총괄·인프라(조경호)**: 아키텍처·`backend/video/`·`infra/`·파이프라인 및 장애·충돌 해결 지원
- **문서 선행 · 최소 변경**: 기능·구조 변경은 `docs/changes/<번호>-<작업명>/PLAN.md`(개조식 20~40줄)를 작업자 확인 후 구현하고 완료 후 `REVIEW.md`를 남깁니다. 문서와 코드가 다르면 추측하지 말고 차이를 먼저 보고하며, 요청 범위 밖 리팩터링과 불필요한 파일 생성을 피합니다.

---

## 2. 작업 위험도(Tier)와 기록·승인 기준

| 등급 | 예시 | 필요한 기록 | 승인 · 공유 기준 |
| :---: | --- | --- | --- |
| **R0** | 코드 분석, 질문 답변(읽기 전용) | 없음 | 승인 불필요 |
| **R1** | 오타·단순 문서 보완, 작은 버그·스타일 수정 | PR/커밋에 이유·검증 요약 | 자체 검증 후 진행 |
| **R2** | 일반 기능 추가, 프론트↔백엔드 연동, 새 엔드포인트 | `docs/changes/` `PLAN.md`·`REVIEW.md` | **작업자 확인** 후 구현 (관련 담당자 공유) |
| **R3** | 인증/권한, 주문/결제, DB 스키마, 서비스 분리, Kafka/송출, Jenkins/HAProxy | `PLAN.md`·`REVIEW.md` + **호환성·롤백 절차** | **작업자 명시적 승인** 후 구현 (공용 영향 시 팀 공유) |
| **R4** | 운영 DB 변경·데이터 삭제, `--force` push | 실행 절차 + 복구 확인 | **파괴적 작업 — 작업자 본인 직접 승인 필수(임의 실행 금지)** |

---

## 3. 아키텍처 · 코드 · SQL 규칙

### 백엔드 (`backend/`)
- **독립 관리**: `backend/` 루트에는 `README.md`만 두고, `user/`·`admin/`·`video/`·`live/`가 각자 `requirements.txt`와 `.env`(`.env.example`)를 관리합니다.
- **스택 · 흐름**: FastAPI + Pydantic v2 + SQLAlchemy Core(`Connection`, `text()`) Raw SQL. 기본 흐름은 `router → repository` 직접 호출이며 `auth/`만 `service.py`·`dependencies.py`를 둡니다.
- **DB · 공통 규약**: `backend/user/` SQL은 `db.py`의 `Conn`에서 `:param` 바인딩으로 실행하고 커서는 `page()`를 사용합니다(MariaDB 10.11 + 인메모리 SQLite 호환). 모든 함수에 타입 힌트, 라우터에 `response_model`을 적고 `logging`·`errors.py`(`AppError`)·`CurrentUser`·`config.py`를 사용합니다.
- **Raw SQL 정렬**: 다중 절 SQL(`backend/user/*/repository.py`, `backend/user/sql/*.sql`)은 `backend/user/product/repository.py`와 동일한 **좌측 거터 정렬 + 선행 쉼표(`, `) + `=` 정렬**을 따릅니다.

```sql
SELECT   p.*
       , b.route_key AS broadcast_key
       , b.title     AS broadcast_title
FROM     products p
LEFT JOIN broadcast_products bp
ON       bp.product_id = p.id
LEFT JOIN broadcasts b
ON       b.id          = bp.broadcast_id
WHERE    p.id          = :product_id
ORDER BY bp.id
LIMIT    1
```

### 프론트엔드 · 파이프라인 · 크롤러
- **프론트엔드(`frontend/`)**: Vue 3 + Vue Router + Vite(JS). API 호출은 `src/features/*/api/`에서 `src/shared/api.js`·`VITE_API_BASE_URL`을 사용하며, 운영 화면에서 API 실패를 목업으로 덮지 않고 로딩·빈 상태·오류를 구분합니다.
- **파이프라인(`pipeline/`) · 크롤러(`scripts/`)**: `scripts/crawlers/`는 단독 VM 실행 전제이므로 `backend/`를 import하지 않습니다. Kafka 워커는 저장 성공 확인 후 오프셋을 커밋합니다. 루트 `/scripts/`만 Git 추적 대상이며 하위 `scripts/`·`lib/`는 `.gitignore` 대상입니다.

### 네이밍과 언어
- 식별자는 영어, 주석·문서·커밋은 한국어로 작성합니다.
- Python·DB·JSON: `snake_case` / 클래스·Vue 컴포넌트: `PascalCase` / JS·컴포저블: `camelCase`(`use`+`camelCase`) / 상수: `UPPER_SNAKE_CASE` / 불리언: `is_`·`has_` / API URL: `/api/` + `kebab-case` 복수 명사(기존 `/api/cart`·`/api/login` 등 예외 유지).

---

## 4. 스키마 · API · 환경변수 변경 규칙

- **DB 스키마(`main`)**: `enshora_user`는 `003_user_schema.sql`·`004_user_demo_seed.sql` 기준(`001`·`002`는 기존 공용 DB 호환 테스트용). 테이블 변경 시 `id`(`AUTO_INCREMENT PRIMARY KEY`)·`created_at`·`updated_at`(`ON UPDATE CURRENT_TIMESTAMP(6)`) 규칙과 호환성·CDC·크롤러 영향을 함께 확인합니다.
- **API · 환경변수**: API 계약 변경 시 제공자·소비자 영향을 함께 확인하고 [SPEC.md](SPEC.md)를 갱신합니다. 새 환경변수는 해당 서비스의 `.env.example`에 키와 설명을 함께 추가합니다.

---

## 5. 영역별 필수 검증 명령

PowerShell 5.1과 Bash 공용으로 **한 줄씩** 실행합니다. (`tests/load/`는 일반 PR 회귀 제외)

| 수정 영역 | 작업 디렉터리 | 필수 검증 명령 |
| --- | --- | --- |
| **백엔드** (`backend/`) | `backend/` | `python -m ruff format --check user admin video live`<br>`python -m ruff check user admin video live`<br>`python -m pytest user/tests -q`<br>`python -m pytest admin/tests -q`<br>`python -m pytest video/tests -q`<br>`python -m pytest live/tests -q` |
| **프론트엔드** (`frontend/`) | `frontend/` | `npm run test`<br>`npm run build` |
| **크롤러** (`scripts/crawlers/`) | 저장소 루트 | `python -m ruff format --check scripts/crawlers`<br>`python -m ruff check scripts/crawlers`<br>`python -m pytest scripts/crawlers/tests -q` |
| **파이프라인** (`pipeline/`) | 작업별 선택 | 변경 범위에 맞는 검증 선택 후 방법·결과·미실행 사유를 `REVIEW.md`에 기록 |
| **인프라 셸** (`infra/`) | 저장소 루트 | `bash -n <수정한_스크립트.sh>` (문법 검증만, 실행 금지) |

- **개발 서버**: `backend/`에서 `python -m uvicorn user.main:app --reload --port 8000` / `frontend/`에서 `npm run dev`

---

## 6. 보안과 운영 보호

- 비밀번호·토큰·인증서·실제 `.env`·대용량 영상(`.mp4`)은 절대 커밋하지 않으며 로그 출력 시 마스킹합니다.
- 문서(`.md`·`.mdx`·`.rst`)에는 사설 IP 앞 세 옥텟을 반복 기재하지 않고 마지막 옥텟(`.8`, `.164`, `.161 ~ .200`)으로 표기합니다(대역 표기는 [INTENT.md](INTENT.md)·[SPEC.md](SPEC.md)에만 유지, `.github/workflows/docs-checks.yml` 자동 검사).
- 운영 DB 변경·데이터 삭제·`--force` push 등 파괴적 작업은 작업자 본인 직접 승인 없이 실행하지 않습니다.

---

## 7. Git · PR · 완료 기준

- **브랜치 · 커밋**: `타입/kebab-case` 브랜치에서 작업해 PR로 병합합니다. 커밋은 `타입(범위): 한국어 설명` 형식입니다.
  - 타입: `feat|fix|refactor|style|docs|test|chore`
  - 범위: `user|admin|video|live|auth|broadcast|catalog|chat|commerce|product|studio|frontend|pipeline|crawler|infra|docs`
- **PR · 배포 라벨**: `.github/PULL_REQUEST_TEMPLATE.md` 작성, `docs/changes/` 작업이면 `PLAN.md`·`REVIEW.md` 링크를 첨부합니다. 배포 라벨(`backend`·`frontend`·`admin`·`video`·`live`)은 운영 배포가 필요할 때만 붙입니다([자동 배포 기준](infra/jenkins/README.md)).
- **완료 보고 · 학습**: 완료 전 5장 검증을 실행해 통과 결과·미실행 사유·남은 이슈를 남깁니다. 반복 버그는 회귀 테스트로, 성능·장애 기록은 `docs/evidence/`에 남기며 팀 공통 실수만 이 문서에 짧게 반영합니다.
