# AGENTS.md — Enshora (`mlo-03-p3-team2`)

초보 개발자·기획자도 바로 읽고 고칠 수 있는 **짧은 코드와 명확한 Raw SQL**을 기준으로 작업합니다.

## 1. 실행 · 검증 명령어

Windows PowerShell 5.1과 Bash 모두 호환되도록 한 줄씩 실행합니다.

```text
# backend/ (의존성 설치 — ruff, pytest, httpx는 별도 설치)
python -m pip install -r user/requirements.txt

# backend/ (개발 서버)
python -m uvicorn user.main:app --reload --port 8000

# backend/ (코드 수정 후 필수 검증)
python -m ruff format --check user admin video live
python -m ruff check user admin video live
python -m pytest user/tests -q

# frontend/ (설치 · 개발 서버 · 검증)
npm install
npm run dev
npm run test
npm run build
```

## 2. 핵심 작업 기준 (항상 따를 것)

- **작업 범위**: 백엔드 핵심 서비스는 `backend/user/` 안에서 자립적으로 개발하며(`config.py`·`errors.py`·`db.py`·`auth/security.py` 포함), `backend/admin/`·`video/`·`live/`는 신규 작업을 위한 기본 FastAPI 스타터(`main.py`) 상태로 두고 해당 서비스 작업 요청 시 구현한다. `backend/` 루트에는 `README.md`만 두고, `requirements.txt`와 `.env`(`.env.example`)는 각 서비스 폴더 안에서 독립 관리한다.
- **서비스 범위**: 라이브 커머스 핵심 기능(`홈·라이브·숏클립·다시보기·검색·인증·장바구니/주문·스튜디오`)에 집중한다.
- **백엔드 아키텍처**: FastAPI + Pydantic v2 + SQLAlchemy Core(`Connection`, `text()`) Raw SQL로 작성한다. 호출 흐름은 `router → repository` 직접 호출을 기본으로 하며, `auth/`만 `service.py`·`dependencies.py`를 둔다.
- **DB 접근·보안**: 모든 SQL은 `backend/user/db.py`의 `Conn` 커넥션에서 SQLAlchemy Core 표준 `conn.execute(text(...), params)`와 `:param` 바인딩으로 직접 실행하고(`.mappings()`, `.first()`, `.scalar()`), 커서 페이지네이션은 `page()`를 사용한다. MariaDB 10.11 단독(인메모리 SQLite 테스트) 기준으로 동작하게 유지한다.
- **코드 간결성**: 요청된 동작에 꼭 필요한 최소 코드만 작성한다. 모든 Python 함수에 타입 힌트를 적고, 라우터는 `response_model`을 지정하며, 로그는 `logging`, 에러는 `backend/user/errors.py`의 `AppError`, 인증 필수 API는 `user: CurrentUser`를 사용한다. 설정은 `backend/user/config.py`에서 읽는다.
- **프론트엔드**: Vue 3 + Vue Router + Vite(JS)로 작성하며, API 요청은 `frontend/src/features/*/api/`에서 수행하고 `frontend/src/shared/api.js`를 기본으로 사용한다. API 주소는 `VITE_API_BASE_URL`로 받는다.
- **비밀정보·승인**: 인증정보와 비밀값은 로컬 `.env`와 환경변수로만 관리하고, 저장소에는 키와 설명만 담은 `*.env.example`을 유지하며 로그 출력 시 마스킹한다. 데이터 삭제, 운영 중단 위험 변경, `--force` push, PR 병합, 운영 환경 변경은 실행 전에 사용자 승인을 먼저 받는다.
- **검증 완료 기준**: 작업 완료 전 1장의 검증 명령으로 린트와 전체 테스트 통과를 확인하고, 결과와 남은 이슈를 간략히 보고한다.

## 3. 기준 파일 포인터 (필요할 때 먼저 읽기)

- **설정·에러·DB 유틸**: `backend/user/config.py` (`Settings`), `backend/user/errors.py` (`AppError`), `backend/user/db.py` (`Database`, `Conn`, `page`, `calc_sale_price`)
- **라우터 등록**: `backend/user/application.py`
- **도메인 구현 예시**: `backend/user/catalog/` (단순 조회·토글), `backend/user/product/` (목록·검색·상세·저장)
- **운영 스키마 / 테스트 시드**: `backend/user/sql/001_schema.sql` (16개 테이블, 22개 FK) / `backend/user/sql/002_demo_seed.sql` (테스트 전용)
- **통합 테스트**: `backend/user/tests/test_user_api.py` (FastAPI `TestClient` + 인메모리 SQLite)
- **프론트 공용 호출·테스트**: `frontend/src/shared/api.js`, 대상 파일 옆 `*.test.js` (`node --test`)

## 4. 상황별 규칙 (When / Then)

- **Raw SQL을 작성할 때**: 다중 절 SQL(`backend/user/*/repository.py`, `backend/user/sql/*.sql`)은 `backend/user/product/repository.py`와 동일한 **좌측 거터(Left-gutter) 정렬 + 선행 쉼표(`, `) + `=` 정렬**로 맞춘다.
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
- **DB 스키마를 바꿀 때**: `backend/user/sql/001_schema.sql`을 갱신하고(테스트 데이터 변경 시 `002_demo_seed.sql` 포함), 기존 16개 테이블의 `id` (`AUTO_INCREMENT PRIMARY KEY`)·`created_at`·`updated_at` (`ON UPDATE CURRENT_TIMESTAMP(6)`) 규칙을 유지한다.
- **환경변수를 바꿀 때**: `backend/<서비스>/.env.example`(예: `backend/user/.env.example`) 또는 `frontend/.env.example`에 키와 설명을 함께 갱신한다.
- **네이밍을 정할 때**: 식별자는 영어, 주석·문서·커밋은 한국어로 쓴다. Python·DB·JSON은 `snake_case`, 클래스·Vue 컴포넌트는 `PascalCase`, JS·컴포저블은 `camelCase` / `use`+`camelCase`, 상수는 `UPPER_SNAKE_CASE`, 불리언은 `is_`·`has_` 접두사를 쓴다. API URL은 `/api/` + `kebab-case` 복수 명사를 기본으로 한다(기존 `/api/cart`·`/api/login` 등 예외 유지).
- **새 스크립트·폴더를 만들 때**: 저장소 루트의 `/scripts/`만 Git 추적 대상이며, 하위 `scripts/`와 `lib/`는 `.gitignore` 대상임을 확인한다.

## 5. Git · 커밋 · PR 워크플로

- **브랜치**: 항상 `타입/kebab-case` 피처 브랜치에서 작업하고 PR로 병합한다 (예: `feat/product-detail`).
- **커밋**: `타입(범위): 한국어 설명` 형식을 따른다 (`feat|fix|refactor|style|docs|test|chore` / `user|auth|broadcast|catalog|chat|commerce|product|studio|frontend|infra|docs`).
- **PR**: `.github/PULL_REQUEST_TEMPLATE.md` 양식을 작성하고 기존 라벨 중 해당하는 것만 붙인다(`backend`·`frontend`는 운영 배포 시, `blue`·`green`은 블루-그린 배포 설정·Jenkins 파이프라인 변경 시). 템플릿의 DB 항목은 `backend/user/` 변경 시 Alembic 대신 `001_schema.sql` 갱신으로 기재한다.
- **CI/CD**: 배포 파이프라인은 로컬·자체 아티팩트 기준으로 동작하게 유지하며, push·PR 시 Discord 알림을 고려해 커밋을 깔끔하게 정리한다.
