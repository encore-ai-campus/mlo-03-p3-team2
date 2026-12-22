# AGENTS.md — mlo-03-p3-team2

AI 에이전트와 팀원이 이 저장소에서 따르는 규칙입니다. **(제안)** 은 팀 확정 전 항목입니다.

## 1. 프로젝트

| 도메인 | 내용 | 백엔드 | 프론트 |
|---|---|---|---|
| 냉장고 | 바코드 상품 저장, 식재료 기반 레시피 추천 | `backend/app/refrigerator/` | `frontend/src/features/refrigerator/` |
| 채팅 | 홈쇼핑 생방송 채팅 감성 분석 | `backend/app/chat/` | `frontend/src/features/chat/` |
| 라이브 | 영상 처리, 판매 예측(ML) | `backend/app/live/` | `frontend/src/features/live/` |

- **백엔드**: Python, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic
- **프론트**: Vue 3 + Vue Router + Vite (JavaScript)
- **DB**: MariaDB, Redis
- **인프라**: HAProxy(SSL) → Nginx → FastAPI, DB는 별도 VM

## 2. 에이전트 원칙

- 수정 전에 관련 코드와 테스트를 확인한다. 요구사항이나 결정 배경을 확인할 때 관련 회의록(`meetings/`)을 참고한다.
- 요청에 필요한 코드, 설정, 테스트, 문서는 도메인이나 폴더에 관계없이 함께 수정할 수 있다. 무관한 변경은 하지 않는다.
- 기존 코드 스타일을 따르고, 차이가 작업 결과나 유지보수에 영향을 줄 때만 알린다.
- 일반적인 구현 세부 사항은 기존 관례에 따라 결정한다. 미정인 주요 설계 결정은 사용자에게 확인한다.
- 변경 범위에 맞춰 검증한다. 기존 오류와 이번 변경으로 발생한 오류를 구분하고, 실행하지 못한 검사는 이유를 보고한다.
- 비밀정보(`.env`, DB 비밀번호, 인증서, 웹훅 URL)는 커밋·출력하지 않는다.
- 팀 VM과 공용 DB는 기존 권한 안에서 조회할 수 있다. 서비스 중단이나 데이터 손실 위험이 있는 변경, 데이터 삭제, `--force` push는 사전 승인을 받는다.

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
| 클래스, Vue 컴포넌트 | `PascalCase` | `RecipeResponse`, `IngredientCard.vue` |
| JS 변수·함수 | `camelCase` | `fetchRecipes()` |
| Vue 컴포저블 | `use` + `camelCase` | `useChatMessages.js` |
| 상수·환경변수 | `UPPER_SNAKE_CASE` | `MAX_RETRY`, `DATABASE_URL` |
| DB 테이블(복수형)·컬럼 | `snake_case` | `chat_messages.created_at` |
| JSON 필드 | `snake_case` | `{"ingredient_id": 1}` |
| API URL | `kebab-case`, 복수 명사 | `/api/v1/recipe-items/{id}` |
| Git 브랜치 | `타입/kebab-case` | `feat/barcode-scan` |

- 불리언은 `is_`, `has_`로 시작한다.
- 백엔드와 프론트 사이 JSON은 `snake_case` 그대로 쓴다.

## 5. 코딩 규칙

**공통**: Python 4칸, JS·Vue 2칸 들여쓰기, 한 줄 100자, UTF-8·LF. 식별자는 영어, 주석·문서·커밋은 한국어.

**Python / FastAPI**
- ruff(포맷·린트), mypy(제안), 모든 함수에 타입 힌트
- 라우터는 `response_model`을 쓰고 Pydantic 스키마로 반환한다.
- 설정은 `app/core/config.py`(pydantic-settings)에서만 읽는다.
- 영상 처리·모델 추론 같은 무거운 작업은 이벤트 루프 밖에서 돌린다.
- `print` 대신 `logging`. 에러 응답은 `{"error": {"code": "...", "message": "..."}}` 형식으로 통일한다.

**Vue / JavaScript**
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
4. 주요 변경 사항, 검증 결과, 남은 문제를 간략히 보고한다. 파일 목록은 필요할 때만 포함한다.

**Git**
- CI/CD 배포 과정에서 GitHub API를 호출하지 않는다.
- `main` 직접 커밋 금지. 브랜치를 만들고 PR로 합친다.
- PR은 `.github/PULL_REQUEST_TEMPLATE.md` 양식으로 작성한다.
- PR 라벨은 기존 라벨 중 해당하는 것만 붙인다.
  - `backend`, `frontend`: 머지 후 해당 영역을 운영 서버에 배포해야 할 때만 머지 전에 붙인다. 둘 다 배포하면 둘 다 붙이고, 문서 수정처럼 배포가 필요 없으면 둘 다 붙이지 않는다.
  - `blue`, `green`: 해당 배포 환경을 변경할 때만 붙인다.
- 커밋: `타입(범위): 한국어 설명`. 예: `feat(refrigerator): 바코드 등록 API 추가`
  - 타입 예시: `feat` `fix` `refactor` `docs` `test` `chore`
  - 범위 예시: `chat` `live` `refrigerator` `core` `db` `frontend` `infra`
- push와 PR은 Discord 알림을 보낼 수 있다. 중간 커밋은 필요에 따라 정리한다.
- PR 전에는 변경 범위에 맞는 검증 결과를 확인한다. 환경변수가 바뀌면 `.env.example`을, API가 바뀌면 관련 문서를 갱신한다. DB 스키마가 바뀌면 Alembic 마이그레이션과 `downgrade`를 작성한다.

## 7. 개발 환경

**명령어**

```bash
# backend/ (pip)
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
# ruff, mypy, pytest, httpx는 requirements.txt에 없으므로 별도로 설치한다.
python -m ruff format . && python -m ruff check . && python -m mypy app && python -m pytest tests -q

# frontend/ (npm)
npm install
npm run dev
npm run test && npm run build
```

**테스트**
- 백엔드: pytest + httpx `AsyncClient`, `backend/tests/<도메인>/test_*.py`
- 프론트: `node --test`, 대상 파일 옆 `*.test.js`
- ML 모델은 테스트에서 가짜 모델로 바꾼다. 실패하는 테스트를 지우거나 skip하지 않는다.

**환경변수**: `.env`는 커밋하지 않고 `.env.example`에 키와 설명만 적는다.

**`.gitignore` 주의**: `[Ss]cripts`, `[Ll]ib` 규칙 때문에 `scripts/`, `lib/` 폴더가 무시된다. 이런 폴더를 만들기 전에 규칙을 고친다.

**Codex**
- 일반적인 개발 작업과 네트워크 조회는 자율적으로 수행한다. 2장의 승인 대상 작업과 운영 환경 변경 등 되돌리기 어려운 작업은 사전 승인을 받는다.

**MCP**
- 작업 목적에 맞는 MCP와 도구를 선택하고 기존 접근 권한과 보안 정책을 준수한다. 토큰은 환경변수로 전달한다.
- GitHub PR은 사용자가 명시적으로 병합을 요청한 경우에만 병합한다.
- 로컬 개발 DB는 개발과 테스트를 위해 읽고 쓸 수 있다. 2장의 승인 기준을 따른다.
