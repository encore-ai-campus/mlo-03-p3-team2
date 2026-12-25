# AGENTS.md — Enshora 개발 규칙 (저장소 헌법)

이 문서는 사람(총괄·초보 백엔드 2명·초보 기획/프론트 1명)과 AI 에이전트가 **항상 지켜야 하는 최소 핵심 규칙**입니다.
**초보자도 바로 읽고 고칠 수 있는 짧은 코드와 명확한 Raw SQL**을 최우선 기준으로 삼습니다.

---

## 1. 작업 시작과 문서 우선순위 (SDLC 흐름)

작업을 시작하기 전에 아래 순서로 기준 문서를 확인합니다.

1. **[AGENTS.md](AGENTS.md)** (이 문서) — 항상 지켜야 할 개발·검증·승인 규칙
2. **[INTENT.md](INTENT.md)** — 프로젝트 목적, 우선순위, 현재 범위 vs 제외 범위
3. **[SPEC.md](SPEC.md)** — 현재 `v2` 실제 구현과 목표 아키텍처, API/DB 계약, 미해결 과제
4. **[PLAN.md](PLAN.md)** — 팀 역할 분담 및 진행 중인 변경(`docs/changes/`) 인덱스
5. **`docs/changes/<번호>-<작업명>/`** — 개별 기능·구조 변경의 `INTENT.md` → `SPEC.md` → `PLAN.md`

- **역할 맞춤 협업 안내 (비차단)**: 작업 속도를 늦추지 않도록 역할 확인을 이유로 작업을 멈추지 않습니다. 필요 시 로컬 `git config user.name`·`user.email`과 [PLAN.md](PLAN.md)의 팀원 표 또는 요청 맥락으로 역할(`총괄` / `백엔드` / `기획·프론트`)을 자연스럽게 파악해 바로 진행하고, 정말 모호할 때만 응답 끝에 짧게 확인합니다. 역할에 따라 작업을 막기보다 **다른 역할과 협업·인계하는 방법**을 함께 안내합니다.
  - **기획·프론트**: `INTENT.md`·요구사항·인수 조건(AC) 정리와 `frontend/` UI·화면 연동 작업을 돕고, API 계약 변경이나 서버 구현이 필요한 부분은 **백엔드·총괄과 상의할 핵심 질문**이나 **GitHub 이슈·`docs/changes/`로 넘기는 방법**을 함께 안내합니다.
  - **백엔드**: `docs/changes/` 선행 문서·구현·Raw SQL·검증 실행을 돕고, 화면·정책·프론트 연동이 모호하면 **기획·프론트 담당자와 확인할 질문**을, `R3` 이상 권한·구조·인프라 영향이 있으면 **총괄과 상의하거나 이슈로 넘길 내용**을 함께 정리합니다.
  - **총괄**: 아키텍처·`SPEC.md` 리뷰, `infra/`·파이프라인 작업, 팀원이 올린 이슈·변경안(`R2`~`R4`) 검토 및 승인을 간결하게 지원합니다.
- **문서 선행 원칙**: 기능 구현이나 구조 변경은 **`INTENT.md`(왜) → `SPEC.md`(무엇) → `PLAN.md`(어떻게)** 순으로 합의한 뒤 코드를 수정합니다.
- **불일치 발견 시**: 문서와 실제 코드가 다르면 임의로 추측하지 말고 차이를 먼저 보고해 기준을 확인합니다.
- **최소 변경 원칙**: 요청 범위를 벗어난 리팩터링이나 불필요한 파일 생성은 하지 않습니다.

---

## 2. 작업 위험도(Tier)와 승인 게이트

모든 작업에 무거운 문서를 쓰지 않고, **위험도에 맞춰 필요한 문서와 승인**을 정합니다.

| 등급 | 예시 | 필요한 문서 | 필수 승인 |
| :---: | --- | --- | --- |
| **R0** | 코드 분석, 질문 답변, 리뷰(읽기 전용) | 없음 | 없음 |
| **R1** | 오타 수정, 단순 문서 보완, 작은 버그·스타일 수정 | PR 본문에 이유·검증 요약 | 담당자/리뷰어 확인 |
| **R2** | 일반 기능 추가, 프론트↔백엔드 API 연동, 새 엔드포인트 | `docs/changes/`에 `INTENT`·`SPEC`·`PLAN` | 기획·프론트(의도) + 총괄(설계·계획) |
| **R3** | 인증/권한, 주문/결제, DB 스키마 변경, 서비스 분리, Kafka/실시간 송출, Jenkins/HAProxy 설정 | `docs/changes/` 3종 + **데이터 호환성·롤백 절차** | 총괄 명시적 승인 필수 |
| **R4** | 운영 DB 변경·데이터 삭제, 트래픽 전환, PR 병합, `--force` push | 실행 절차 + 복구 확인 | **실행 전 사용자(총괄) 직접 승인 필수** |

---

## 3. 아키텍처 · 코드 · SQL 규칙

### 백엔드 (`backend/`)
- **서비스 독립성**: `backend/` 루트에는 `README.md`만 두고, `user/`·`admin/`·`video/`·`live/` 각 폴더가 자신의 `requirements.txt`와 `.env`(`.env.example`)를 독립 관리합니다.
- **기술 스택과 흐름**: FastAPI + Pydantic v2 + SQLAlchemy Core(`Connection`, `text()`) Raw SQL로 작성합니다. 호출 흐름은 `router → repository` 직접 호출을 기본으로 하며, `auth/`만 `service.py`·`dependencies.py`를 둡니다.
- **DB 접근**: `backend/user/`의 모든 SQL은 `backend/user/db.py`의 `Conn`에서 `conn.execute(text(...), params)`와 `:param` 바인딩으로 실행하고, 커서 페이지네이션은 `page()`를 사용합니다. MariaDB 10.11(테스트는 인메모리 SQLite) 호환을 유지합니다.
- **코드 기본기**: 모든 Python 함수에 타입 힌트를 적고, 라우터는 `response_model`을 지정합니다. 로그는 `logging`, 에러는 `backend/user/errors.py`의 `AppError`, 인증 필수 API는 `user: CurrentUser`, 설정은 `backend/user/config.py`를 사용합니다.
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

### 프론트엔드 (`frontend/`)
- Vue 3 + Vue Router + Vite(JS)로 작성하며, API 호출은 `frontend/src/features/*/api/`에 두고 `frontend/src/shared/api.js`와 `VITE_API_BASE_URL`을 사용합니다.
- 운영 화면에서 API 실패를 데모 목업으로 몰래 덮지 말고, 로딩·빈 상태·오류 상태를 구분합니다.

### 파이프라인 · 크롤러 (`pipeline/`, `scripts/`)
- `scripts/crawlers/`는 별도 VM 단독 실행을 전제로 하므로 `backend/`를 직접 import하지 않습니다.
- `pipeline/` 워커(Kafka 컨슈머 등)는 저장 성공 확인 후 오프셋을 커밋하는 원칙을 유지합니다.
- 저장소 루트의 `/scripts/`만 Git 추적 대상이며, 하위 `scripts/`와 `lib/`는 `.gitignore` 대상입니다.

### 네이밍과 언어
- 식별자는 영어, 주석·문서·커밋은 한국어로 작성합니다.
- Python·DB·JSON: `snake_case` / 클래스·Vue 컴포넌트: `PascalCase` / JS·컴포저블: `camelCase` (`use`+`camelCase`) / 상수: `UPPER_SNAKE_CASE` / 불리언: `is_`·`has_` 접두사.
- API URL은 `/api/` + `kebab-case` 복수 명사를 기본으로 합니다(기존 `/api/cart`·`/api/login` 등 예외 유지).

---

## 4. DB 스키마 · API · 환경변수 변경 규칙

- **DB 스키마(`v2` 기준)**: 현재 권위 있는 스키마는 `backend/user/sql/001_schema.sql`입니다(`v1` 레거시 테이블은 사용하지 않음). 테이블 변경 시 `id`(`AUTO_INCREMENT PRIMARY KEY`)·`created_at`·`updated_at`(`ON UPDATE CURRENT_TIMESTAMP(6)`) 규칙을 지키고, 테스트 시드(`002_demo_seed.sql`)와 기존 데이터 호환성·크롤러(`scripts/crawlers/storage.py`) 영향을 함께 확인합니다.
- **API 계약 변경**: 요청/응답 형식을 바꿀 때는 제공자(백엔드) 테스트와 소비자(프론트엔드/워커) 영향을 같이 확인하고, 완료 후 [SPEC.md](SPEC.md)를 갱신합니다.
- **환경변수 변경**: 새 키를 추가·변경하면 해당 서비스의 `.env.example`(`backend/<서비스>/.env.example`, `frontend/.env.example`, `scripts/crawlers/.env.example`)에 키와 설명을 함께 반영합니다.

---

## 5. 영역별 실행 및 검증 명령 (수정 후 필수 실행)

Windows PowerShell 5.1과 Bash 모두 호환되도록 **한 줄씩** 실행합니다.

| 수정 영역 | 작업 디렉터리 | 필수 검증 명령 |
| --- | --- | --- |
| **백엔드** (`backend/`) | `backend/` | `python -m ruff format --check user admin video live`<br>`python -m ruff check user admin video live`<br>`python -m pytest user/tests -q` |
| **프론트엔드** (`frontend/`) | `frontend/` | `npm run test`<br>`npm run build` |
| **크롤러** (`scripts/crawlers/`) | 저장소 루트 | `python -m ruff format --check scripts/crawlers`<br>`python -m ruff check scripts/crawlers`<br>`python -m pytest scripts/crawlers/tests -q` |
| **파이프라인** (`pipeline/mongodb/`) | 저장소 루트 | `python -m ruff check pipeline/mongodb`<br>`python -m pytest pipeline/mongodb/test_consumer.py -q` |
| **인프라 셸** (`infra/`) | 저장소 루트 | `bash -n <수정한_스크립트.sh>` (실행 금지, 문법 검증만) |

- **개발 서버 실행**: `backend/`에서 `python -m uvicorn user.main:app --reload --port 8000` / `frontend/`에서 `npm run dev`
- `tests/load/`는 별도 실험용 부하테스트 도구이므로 일반 PR 회귀 테스트로 실행하지 않습니다.

---

## 6. 보안과 운영 보호

- 비밀번호·토큰·인증서·실제 `.env` 파일은 절대 저장소에 커밋하지 않으며, 로그 출력 시 마스킹합니다.
- 대용량 영상 파일(`.mp4` 등)은 저장소에 커밋하지 않고 별도 미디어 경로로 관리합니다.
- 데이터 삭제, 운영 DB 변경, 트래픽 전환, `--force` push, PR 병합은 반드시 총괄(사용자) 사전 승인을 받습니다.

---

## 7. Git · 커밋 · PR 워크플로

- **브랜치**: 항상 `타입/kebab-case` 피처 브랜치에서 작업하고 PR로 병합합니다(예: `feat/broadcast-list-api`).
- **커밋**: `타입(범위): 한국어 설명` 형식을 따릅니다.
  - 타입: `feat|fix|refactor|style|docs|test|chore`
  - 범위: `user|admin|video|live|auth|broadcast|catalog|chat|commerce|product|studio|frontend|pipeline|crawler|infra|docs`
- **PR**: `.github/PULL_REQUEST_TEMPLATE.md`를 작성하고, 변경이 `docs/changes/` 작업이면 해당 `INTENT`/`SPEC`/`PLAN` 링크를 함께 적습니다. 배포 라벨(`backend`·`frontend`)은 운영(`main`) 배포가 필요할 때만 붙입니다.

---

## 8. 완료 기준과 폐쇄 루프 학습

- 작업 완료 보고 전, 위 5장의 해당 영역 검증을 실행하고 **통과 결과·미실행 사유·남은 이슈**를 간략히 남깁니다.
- 반복될 수 있는 버그는 회귀 테스트로 남기고, 성능 측정·장애 기록은 `docs/evidence/`에 남겨 다음 `INTENT.md`의 근거로 연결합니다.
- 팀 전체가 반복해서 겪는 저장소 공통 실수만 이 `AGENTS.md`에 짧은 규칙으로 추가합니다.
