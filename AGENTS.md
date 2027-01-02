# AGENTS.md — Enshora 개발 규칙 (저장소 헌법)

이 문서는 사람(총괄·초보 백엔드 2명·초보 기획/프론트 1명)과 AI 에이전트가 **항상 지켜야 하는 최소 핵심 규칙**입니다.
**초보자도 바로 읽고 고칠 수 있는 짧은 코드와 명확한 Raw SQL**을 최우선 기준으로 삼습니다.

---

## 1. 작업 시작과 문서 우선순위 (SDLC 흐름)

작업을 시작하기 전에 아래 순서로 기준 문서를 확인합니다.

1. **[AGENTS.md](AGENTS.md)** (이 문서) — 항상 지켜야 할 개발·검증·작업 안전 규칙
2. **[INTENT.md](INTENT.md)** — 프로젝트 목적, 우선순위, 현재 범위 vs 제외 범위
3. **[SPEC.md](SPEC.md)** — 현재 `main` 실제 구현과 목표 아키텍처, API/DB 계약, 미해결 과제
4. **[PLAN.md](PLAN.md)** — 팀 역할 분담과 작업 절차
5. **`docs/changes/<번호>-<작업명>/`** — 개별 기능·구조 변경의 `PLAN.md`(구현 전) · `REVIEW.md`(구현 후)

- **역할 맞춤 협업 안내 (비차단)**: 작업 속도를 늦추지 않도록 역할 확인을 이유로 작업을 멈추지 않습니다. 작업 시작 시 로컬 `git config user.name`·`user.email`을 [PLAN.md](PLAN.md) 팀원 표와 먼저 대조해 현재 작업자를 파악하고, Git 설정이 없거나 모호할 때만 요청 맥락으로 추정해 바로 진행합니다. 우리 팀은 별도의 외부 리뷰어·타인 승인 절차 없이 각자 담당 영역을 자율적으로 구현·배포하며, 다른 담당자 영역과 겹치거나 문제가 생겼을 때 공유·협업할 내용을 함께 안내합니다.
  - **기획·프론트·어드민(이자연)**: `INTENT.md`·요구사항·인수 조건(AC) 정리와 `frontend/`·`backend/admin/` 구현을 돕고, 다른 백엔드 서비스(`user`·`live`·`video`)와 계약이 겹치면 해당 담당자와 공유할 내용이나 GitHub 이슈로 넘길 내용을 함께 정리합니다.
  - **서비스·라이브 백엔드(전희정·이세훈)**: `docs/changes/` 정리·구현·Raw SQL·검증 실행을 돕고, 화면·정책 연동이 필요하면 기획·프론트(이자연)와 공유할 내용을, 공용 DB·인프라 영향이나 장애 위험이 있으면 총괄(조경호)과 공유할 내용을 함께 정리합니다.
  - **총괄·인프라(조경호)**: 아키텍처·`backend/video/`·`infra/`·파이프라인 작업과 장애·충돌 해결(트러블슈팅)을 간결하게 지원합니다.
- **문서 선행 원칙**: 기능 구현이나 구조 변경은 `docs/changes/<번호>-<작업명>/PLAN.md`에 의도·계약·계획을 **간결하게(개조식 20~40줄 이내)** 정리해 **현재 작업자(사용자)의 확인·승인**을 받은 뒤 코드를 수정하고, 완료 후 `REVIEW.md`에 검증·리뷰 결과를 짧게 남깁니다(외부 리뷰어·타인 승인 대기는 없음).
- **불일치 발견 시**: 문서와 실제 코드가 다르면 임의로 추측하지 말고 차이를 먼저 보고해 기준을 확인합니다.
- **최소 변경 원칙**: 요청 범위를 벗어난 리팩터링이나 불필요한 파일 생성은 하지 않습니다.

---

## 2. 작업 위험도(Tier)와 기록·승인 기준

우리 팀은 별도의 외부 리뷰어·타인 승인 절차 없이 각자 담당 영역을 자율적으로 구현·배포합니다. 대신 에이전트는 **위험도에 맞춰 필요한 기록을 남기고, 현재 작업자(사용자 본인)의 확인·승인**을 받아 진행합니다.

| 등급 | 예시 | 필요한 기록 | 작업자 승인 · 공유 기준 |
| :---: | --- | --- | --- |
| **R0** | 코드 분석, 질문 답변(읽기 전용) | 없음 | 승인 불필요, 바로 진행 |
| **R1** | 오타 수정, 단순 문서 보완, 작은 버그·스타일 수정 | PR/커밋에 이유·검증 요약 | 자체 검증 후 진행 |
| **R2** | 일반 기능 추가, 프론트↔백엔드 API 연동, 새 엔드포인트 | `docs/changes/`에 `PLAN.md` · `REVIEW.md` | **작업자 확인·승인** 후 구현 (API/화면이 겹치는 담당자에게 공유) |
| **R3** | 인증/권한, 주문/결제, DB 스키마 변경, 서비스 분리, Kafka/실시간 송출, Jenkins/HAProxy 설정 | `docs/changes/` `PLAN.md` · `REVIEW.md` + **데이터 호환성·롤백 절차** | **작업자 명시적 승인** 후 구현 (공용 DB·인프라 영향 시 팀에 공유) |
| **R4** | 운영 DB 변경·데이터 삭제, `--force` push | 실행 절차 + 복구 확인 | **파괴적 작업 — 실행 전 작업자 본인 직접 승인 필수(에이전트 임의 실행 금지)** |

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

- **User DB 스키마(`main` 기준)**: `enshora_user`는 `backend/user/sql/003_user_schema.sql`과 테스트 시드 `004_user_demo_seed.sql`을 사용합니다. `001_schema.sql`·`002_demo_seed.sql`은 기존 공유 DB의 호환 테스트 기준입니다. 테이블 변경 시 `id`(`AUTO_INCREMENT PRIMARY KEY`)·`created_at`·`updated_at`(`ON UPDATE CURRENT_TIMESTAMP(6)`) 규칙을 지키고, 데이터 호환성·CDC·크롤러 API 계약의 영향을 함께 확인합니다.
- **API 계약 변경**: 요청/응답 형식을 바꿀 때는 제공자(백엔드) 테스트와 소비자(프론트엔드/워커) 영향을 같이 확인하고, 완료 후 [SPEC.md](SPEC.md)를 갱신합니다.
- **환경변수 변경**: 새 키를 추가·변경하면 해당 서비스의 `.env.example`(`backend/<서비스>/.env.example`, `frontend/.env.example`, `scripts/crawlers/.env.example`)에 키와 설명을 함께 반영합니다.

---

## 5. 영역별 실행 및 검증 명령 (수정 후 필수 실행)

Windows PowerShell 5.1과 Bash 모두 호환되도록 **한 줄씩** 실행합니다.

| 수정 영역 | 작업 디렉터리 | 필수 검증 명령 |
| --- | --- | --- |
| **백엔드** (`backend/`) | `backend/` | `python -m ruff format --check user admin video live`<br>`python -m ruff check user admin video live`<br>`python -m pytest user/tests -q`<br>`python -m pytest admin/tests -q`<br>`python -m pytest video/tests -q`<br>`python -m pytest live/tests -q` |
| **프론트엔드** (`frontend/`) | `frontend/` | `npm run test`<br>`npm run build` |
| **크롤러** (`scripts/crawlers/`) | 저장소 루트 | `python -m ruff format --check scripts/crawlers`<br>`python -m ruff check scripts/crawlers`<br>`python -m pytest scripts/crawlers/tests -q` |
| **파이프라인** (`pipeline/`) | 작업별 선택 | 작업자가 변경 범위와 실행 환경에 맞는 검증을 선택합니다. 검증 방법·결과와 미실행 사유는 해당 작업의 `REVIEW.md`에 기록합니다. |
| **인프라 셸** (`infra/`) | 저장소 루트 | `bash -n <수정한_스크립트.sh>` (실행 금지, 문법 검증만) |

- **개발 서버 실행**: `backend/`에서 `python -m uvicorn user.main:app --reload --port 8000` / `frontend/`에서 `npm run dev`
- `tests/load/`는 별도 실험용 부하테스트 도구이므로 일반 PR 회귀 테스트로 실행하지 않습니다.

---

## 6. 보안과 운영 보호

- 비밀번호·토큰·인증서·실제 `.env` 파일은 절대 저장소에 커밋하지 않으며, 로그 출력 시 마스킹합니다.
- 문서(`.md`·`.mdx`·`.rst`)에는 사설 IP 전체 주소(앞 세 옥텟 포함)를 반복 기재하지 않고 마지막 옥텟(`.8`, `.164`, `.161 ~ .200`)으로 표기합니다(대역 표기는 [INTENT.md](INTENT.md)·[SPEC.md](SPEC.md)에만 유지하며 `.github/workflows/docs-checks.yml`이 자동 검사합니다).
- 대용량 영상 파일(`.mp4` 등)은 저장소에 커밋하지 않고 별도 미디어 경로로 관리합니다.
- 데이터 삭제, 운영 DB 변경, `--force` push 등 복구가 어려운 파괴적 작업은 에이전트가 임의로 실행하지 않고 반드시 작업자 본인의 직접 확인을 받습니다.

---

## 7. Git · 커밋 · PR 워크플로

- **브랜치**: 항상 `타입/kebab-case` 피처 브랜치에서 작업하고 PR로 병합합니다(예: `feat/broadcast-list-api`).
- **커밋**: `타입(범위): 한국어 설명` 형식을 따릅니다.
  - 타입: `feat|fix|refactor|style|docs|test|chore`
  - 범위: `user|admin|video|live|auth|broadcast|catalog|chat|commerce|product|studio|frontend|pipeline|crawler|infra|docs`
- **PR**: `.github/PULL_REQUEST_TEMPLATE.md`를 작성하고, 변경이 `docs/changes/` 작업이면 해당 `PLAN.md`·`REVIEW.md` 링크를 함께 적습니다. 배포 라벨(`backend`·`frontend`·`admin`·`video`·`live`)은 운영(`main`) 배포가 필요할 때만 붙입니다([자동 배포 기준](infra/jenkins/README.md)에 따라 문서·테스트만 바뀐 서비스는 자동 라벨링 제외).

---

## 8. 완료 기준과 폐쇄 루프 학습

- 작업 완료 보고 전, 위 5장의 해당 영역 검증을 실행하고 **통과 결과·미실행 사유·남은 이슈**를 간략히 남깁니다.
- 반복될 수 있는 버그는 회귀 테스트로 남기고, 성능 측정·장애 기록은 `docs/evidence/`에 남겨 다음 `INTENT.md`의 근거로 연결합니다.
- 팀 전체가 반복해서 겪는 저장소 공통 실수만 이 `AGENTS.md`에 짧은 규칙으로 추가합니다.
