# AGENTS.md — mlo-03-p3-team2

AI 에이전트와 팀원이 이 저장소에서 따르는 규칙입니다. **(제안)** 은 팀 확정 전 항목입니다.

## 1. 프로젝트

| 도메인 | 내용 | 백엔드 | 프론트 |
|---|---|---|---|
| 냉장고 | 바코드 상품 저장, 식재료 기반 레시피 추천 | `backend/app/refrigerator/` | `frontend/src/features/refrigerator/` |
| 채팅 | 홈쇼핑 생방송 채팅 감성 분석 | `backend/app/chat/` | `frontend/src/features/chat/` |
| 라이브 | 영상 처리, 판매 예측(ML) | `backend/app/live/` | `frontend/src/features/live/` |

- **백엔드**: Python, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic
- **프론트**: React + TypeScript + Vite (제안)
- **DB**: MariaDB, Redis
- **인프라**: HAProxy(SSL) → Nginx → FastAPI, DB는 별도 VM

## 2. 에이전트 원칙

- 수정 전에 관련 코드와 테스트를 확인한다. 요구사항이나 결정 배경을 확인할 때 관련 회의록(`meetings/`)을 참고한다.
- 요청에 필요한 코드, 설정, 테스트, 문서는 도메인이나 폴더에 관계없이 함께 수정할 수 있다. 무관한 변경은 하지 않는다.
- 기존 코드 스타일이 이 문서와 다르면 기존 코드를 따르고 보고한다.
- 미정 사항은 혼자 정하지 않는다.
- 변경 범위에 맞춰 검증한다. 기존 오류와 이번 변경으로 발생한 오류를 구분하고, 실행하지 못한 검사는 이유를 보고한다.
- 비밀정보(`.env`, DB 비밀번호, 인증서, 웹훅 URL)는 커밋·출력하지 않는다.
- 팀 VM·공용 DB 작업, 데이터 삭제, `--force` push는 승인 후에만 한다.

## 3. 구조

```
backend/app/
├── main.py
├── core/          # 설정, 보안, 로깅, 공통 예외
├── db/            # DB 세션, Base 모델, Redis
└── <도메인>/       # chat, live, refrigerator
    ├── router.py      # 요청·응답만
    ├── schemas.py     # Pydantic
    ├── models.py      # SQLAlchemy
    ├── service.py     # 비즈니스 로직
    ├── repository.py  # DB 접근
    └── ml/            # (필요 시) 모델 로딩·추론
backend/migrations/    # Alembic
backend/tests/<도메인>/

frontend/src/
├── features/<도메인>/{api,components,hooks}/
├── pages/
├── shared/        # (제안) 공용 컴포넌트·훅·유틸
└── styles/
```

- 백엔드 호출 방향: `router → service → repository`. 도메인끼리는 `service`만 호출한다.
- 프론트 서버 호출은 `features/*/api/`에서만 한다. 기능끼리 공유할 것은 `shared/`로 옮긴다.

## 4. 네이밍

| 대상 | 규칙 | 예시 |
|---|---|---|
| Python 변수·함수·파일 | `snake_case` | `get_recipe()`, `recipe_service.py` |
| 클래스, React 컴포넌트·타입 | `PascalCase` | `RecipeResponse`, `IngredientCard.tsx` |
| JS/TS 변수·함수 | `camelCase` | `fetchRecipes()` |
| React 훅 | `use` + `camelCase` | `useChatMessages.ts` |
| 상수·환경변수 | `UPPER_SNAKE_CASE` | `MAX_RETRY`, `DATABASE_URL` |
| DB 테이블(복수형)·컬럼 | `snake_case` | `chat_messages.created_at` |
| JSON 필드 | `snake_case` | `{"ingredient_id": 1}` |
| API URL | `kebab-case`, 복수 명사 | `/api/v1/recipe-items/{id}` |
| Git 브랜치 | `타입/kebab-case` | `feat/barcode-scan` |

- 불리언은 `is_`, `has_`로 시작한다.
- 백엔드와 프론트 사이 JSON은 `snake_case` 그대로 쓴다. 프론트 타입도 같은 이름으로 정의한다.

## 5. 코딩 규칙

**공통**: Python 4칸, TS 2칸 들여쓰기, 한 줄 100자, UTF-8·LF. 식별자는 영어, 주석·문서·커밋은 한국어.

**Python / FastAPI**
- ruff(포맷·린트), mypy(제안), 모든 함수에 타입 힌트
- 라우터는 `response_model`을 쓰고 Pydantic 스키마로 반환한다.
- 설정은 `app/core/config.py`(pydantic-settings)에서만 읽는다.
- 영상 처리·모델 추론 같은 무거운 작업은 이벤트 루프 밖에서 돌린다.
- `print` 대신 `logging`. 에러 응답은 `{"error": {"code": "...", "message": "..."}}` 형식으로 통일한다.

**React / TypeScript**
- `strict`, `any` 금지, ESLint + Prettier
- 함수형 컴포넌트, named export
- API 주소는 `VITE_API_BASE_URL`로 받는다.

**DB / Redis**
- 스키마 변경은 Alembic 마이그레이션으로만 한다.
- 모든 테이블에 `id`, `created_at`, `updated_at`을 둔다.
- SQL은 MariaDB를 기준으로 작성한다.
- Redis 키는 `도메인:대상:id` 형식으로 쓰고 TTL을 둔다.

**ML / 데이터**
- 모델 파일·영상·대용량 데이터는 git에 올리지 않는다. 받는 방법은 `docs/`에 적는다.
- 채팅 데이터의 닉네임 등 개인정보는 가명 처리 후 저장한다.

## 6. 작업 절차

1. 복잡하거나 영향 범위가 큰 작업은 간략한 계획을 공유한다. 별도 승인이 필요한 경우가 아니면 바로 진행한다.
2. 변경을 작게 유지하고 동작이 바뀌면 관련 테스트를 추가하거나 갱신한다.
3. 코드 변경 시 7장을 참고해 관련 린트, 타입 검사, 테스트를 실행한다. 문서만 변경하면 내용과 형식을 확인한다.
4. 바꾼 내용, 파일 목록, 검사 결과, 남은 문제를 보고한다.

**Git**
- `main` 직접 커밋 금지. 브랜치를 만들고 PR로 합친다.
- 프로젝트 팀원(GitHub 사용자명): `naelonambul`, `hun117`, `naturedevworks`, `gmlwjd0055`. 팀원 변경 시 이 목록을 갱신한다.
- PR은 `.github/PULL_REQUEST_TEMPLATE.md` 양식으로 작성한다.
- PR 생성 시 변경 영역에 맞는 라벨을 붙인다: `frontend`, `backend`, `db`, `docs`. 여러 영역을 바꾸면 해당 라벨을 모두 붙인다. 블루-그린 배포 설정이나 Jenkins 배포 파이프라인을 변경하면 추가로 `blue` 또는 `green`을 붙인다. `blue`와 `green`은 코드 영역이 아니라 배포 환경을 구분하는 라벨이므로, 실제로 해당 환경을 변경하는 PR에만 사용한다. 저장소에 해당 라벨이 없으면 만들거나 저장소 관리자에게 추가를 요청한다.
- PR 생성 시 위 팀원 목록에서 PR 작성자를 제외한 나머지 팀원에게 리뷰(Reviewer)를 요청하고, 작업 책임자를 어사이니(Assignee)로 지정한다. 팀원 수가 많아 GitHub 제한에 걸리면 가능한 범위에서 지정하고 사유를 알린다.
- GitHub CLI로 생성하는 경우에도 해당하는 모든 라벨, 리뷰어, 어사이니를 지정한다. 예: `gh pr create --assignee <담당자> --reviewer <리뷰어> --label backend --label docs`
- 커밋: `타입(범위): 한국어 설명`. 예: `feat(refrigerator): 바코드 등록 API 추가`
  - 타입: `feat` `fix` `refactor` `docs` `test` `chore`
  - 범위: `chat` `live` `refrigerator` `core` `db` `frontend` `infra`
- push·PR은 Discord로 팀에 알림이 간다. 중간 커밋은 정리한 뒤 push한다.
- PR 전에는 변경 범위에 맞는 검증 결과와 라벨·리뷰어·어사이니 지정을 확인한다. 환경변수가 바뀌면 `.env.example`을, API가 바뀌면 관련 문서를 갱신한다. DB 스키마가 바뀌면 Alembic 마이그레이션과 `downgrade`를 작성한다.

## 7. 개발 환경

**명령어** (제안 — 패키지 설정 후 확정)

```bash
# backend/ (uv)
uv sync
uv run uvicorn app.main:app --reload
uv run ruff format . && uv run ruff check . && uv run mypy app && uv run pytest

# frontend/ (npm)
npm install
npm run dev
npm run lint && npm run typecheck && npm run test
```

**테스트**
- 백엔드: pytest + httpx `AsyncClient`, `backend/tests/<도메인>/test_*.py`
- 프론트: Vitest + Testing Library, 컴포넌트 옆 `*.test.tsx`
- ML 모델은 테스트에서 가짜 모델로 바꾼다. 실패하는 테스트를 지우거나 skip하지 않는다.

**환경변수**: `.env`는 커밋하지 않고 `.env.example`에 키와 설명만 적는다.

**`.gitignore` 주의**: `[Ss]cripts`, `[Ll]ib` 규칙 때문에 `scripts/`, `lib/` 폴더가 무시된다. 이런 폴더를 만들기 전에 규칙을 고친다.

**Codex**
- 일반적인 개발 작업과 네트워크 조회는 자율적으로 수행한다. 2장의 승인 대상 작업과 운영 환경 변경 등 되돌리기 어려운 작업은 사전 승인을 받는다.

**MCP**
- 작업 목적에 맞는 MCP와 도구를 선택하고 기존 접근 권한과 보안 정책을 준수한다. 토큰은 환경변수로 전달한다.
- GitHub PR 병합은 금지한다. DB 도구는 로컬 DB 읽기 전용으로 사용한다.
