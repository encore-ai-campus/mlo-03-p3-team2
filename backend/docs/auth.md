# 회원가입 및 로그인 API

일반 사용자는 `POST /api/login`, 관리자는 `POST /api/admin`으로 로그인합니다.
이 경로는 JSON API이며 로그인 화면은 프론트엔드에서 구현합니다.
전체 요청·응답 스키마는 실행 후 `/docs`에서 확인할 수 있습니다.

## 실행 준비

`backend/`에서 가상환경을 활성화한 뒤 실행합니다.

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

회원·상품·검색 API를 따로 실행하려면 `backend/`에서 `python -m user`를 사용합니다.
기본 주소는 `http://127.0.0.1:8000`입니다.

관리자 API는 `backend/`에서 다음 명령으로 실행합니다. 기본 주소는
`http://127.0.0.1:8100`입니다.

```powershell
python -m admin
```

관리자 앱은 기존 `/api/admin`, `/api/admin/signup`, `/api/admin/me`와
`/health`를 제공합니다. 기존 통합 앱에서도 같은 관리자 경로를 사용할 수 있습니다.

`.env.example`을 참고해 `.env`의 `DB_*`, 서비스별 `*_DB_*`와 `AUTH_SECRET_KEY`를 설정합니다.
비밀키는 32자 이상의 무작위 문자열이어야 하며 모든 서버 인스턴스에 같은 값을
설정합니다. 배포 서버에도 별도로 설정해야 합니다. `AUTH_TOKEN_EXPIRE_MINUTES`의
기본값은 30분입니다. `DATABASE_URL`은 로컬 테스트 등에서 `DB_*`보다 우선합니다.
비밀키가 없으면 토큰 발급·검증을 거부합니다.

관리자 가입을 사용하려면 백엔드에 32자 이상의 무작위 `ADMIN_SIGNUP_KEY`를 설정합니다.
JWT 서명키와 다른 값을 사용하고 가입이 허가된 사람에게만 전달합니다.
설정하지 않으면 관리자 가입 요청을 503으로 거부합니다.

일반 회원 API는 `enshora_user.users`, 관리자 API는 `enshora_admin.admin_accounts`를 사용합니다.
각 DB와 역할별 기존 계정 이관 SQL은 [서비스 DB 전환 안내](service-db-routing.md)에 있습니다.
서버 시작 시 테이블·관리자를 자동 생성하지 않습니다. SQLAlchemy는 연결과
파라미터 바인딩에만 사용하며 ORM 모델·Session·자동 생성 쿼리는 사용하지 않습니다.
일반 회원 조회·저장은 `user/auth/repository.py`, 관리자 조회·저장은 같은 저장소의
`admin_accounts` 경로로 명시적인 SQL문을 실행합니다.
동기 DB 작업과 Argon2 해시는 FastAPI 동기 의존성·라우터의 스레드 풀에서 실행합니다.

빈 DB 설정과 기존 회원 데이터 이관 절차는 [MariaDB 마이그레이션 안내](mariadb-migrations.md)를 참고합니다.

## 엔드포인트

| 메서드 | 경로 | 인증 | 동작 |
|---|---|---|---|
| POST | `/api/signup` | 없음 | 일반 사용자 가입, 201 |
| POST | `/api/admin/signup` | 관리자 가입키 | 관리자 계정 생성, 201 |
| POST | `/api/login` | 없음 | 일반 계정만 로그인, 200 |
| POST | `/api/admin` | 없음 | 관리자 계정만 로그인, 200 |
| GET | `/api/me` | Bearer 토큰 | 현재 로그인 계정 조회 |
| GET | `/api/admin/me` | 관리자 Bearer 토큰 | 관리자 권한 확인 및 계정 조회 |

기존 `/signup`, `/login`, `/admin`, `/admin/signup`, `/me`, `/admin/me` API도
호환 경로로 계속 지원합니다. `/docs`에는 `/api` 경로를 표시합니다.

## 프론트엔드 연결 계약

일반 호스트 `enshora.kro.kr`과 관리자 호스트 `admin.enshora.kro.kr`의 `/login`, `/signup`은
프론트엔드에서 처리하고 각 호스트의 위 `/api/*`로 요청을 보냅니다.
가입 본문은 `login_id`, `password`, `email`, 로그인 본문은 `login_id`, `password`입니다.
비밀번호 확인 값과 `role`은 전송하지 않습니다.

별도 포트에서 개발할 때는 백엔드 기준 주소 `http://127.0.0.1:8000/api`를 사용합니다.
브라우저 Origin은 기본적으로 `http://localhost:5173`, `http://127.0.0.1:5173`을 허용합니다.
다른 포트나 배포 도메인을 사용한다면 백엔드 `.env`의 `CORS_ALLOWED_ORIGINS`를 JSON
배열로 설정하고 서버를 재시작합니다. 빈 배열은 교차 출처 허용을 끕니다.
같은 출처로 배포할 때는 프록시가 `/api/*`를 백엔드로 전달하도록 설정합니다.

쿠키 대신 `Authorization: Bearer <access_token>` 헤더를 사용하므로 브라우저 요청에서
`credentials: 'include'`를 설정하지 않습니다.

회원가입 요청:

```json
{
  "login_id": "sample-user",
  "password": "example-password-123!",
  "email": "sample@example.com"
}
```

관리자 가입은 같은 JSON 형식으로 `POST /api/admin/signup`에 보내며, 가입키는
`X-Admin-Signup-Key` 헤더로 전달합니다. 서버가 가입키를 확인하면 `role=admin`으로
저장합니다. 키가 없거나 틀리면 403을 반환합니다. 두 가입 API의 아이디와 이메일은
각 API의 소유 DB 안에서 중복을 검사합니다. 분리 후에는 회원과 관리자 사이에 같은 아이디나 이메일을
둘 다 등록할 수 있습니다.

웹에서는 `https://admin.enshora.kro.kr/signup` 폼에 키를 입력합니다. Swagger를 쓸 경우
Authorize의 `AdminSignupKey`에 입력합니다. 실제 가입키는 HTTPS로 보내며
프론트엔드 소스와 `VITE_*` 환경변수에 넣지 않습니다.

로그인 요청은 `/api/login`, `/api/admin` 모두 같은 형식입니다.

```json
{
  "login_id": "sample-user",
  "password": "example-password-123!"
}
```

아이디는 영문·숫자·밑줄·마침표·하이픈 3~50자입니다. 양끝 공백 제거 후 소문자로
저장·조회합니다. 이메일은 유효한 주소이며 소문자로 저장합니다. 가입 비밀번호는
8~128자로 제한하며 공백 제거·소문자 변환을 하지 않습니다. 로그인은 기존 비밀번호
검증을 위해 1~128자를 받습니다. 아이디·이메일 중복은 409입니다.
`role`, `is_active` 등 정의되지 않은 요청 필드는 422로 거부합니다.

가입 응답은 `id`, `login_id`, `email`, `role`, `is_active`, `created_at`, `updated_at`을
반환합니다. 비밀번호와 해시는 반환하지 않습니다. 로그인 응답은 다음 구조입니다.

```text
{
  "access_token": "발급된 JWT",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": { 가입 응답과 동일한 계정 정보 }
}
```

보호된 API에는 `Authorization: Bearer <access_token>` 헤더를 보냅니다. 토큰은 HS256으로
서명하며 만료 시각·발급자·대상·사용자 번호·역할을 검증합니다. 회원 API와 관리자 API는
각자 소유 DB에서 최신 계정 활성 여부와 역할을 확인합니다. 삭제·비활성화·역할 변경 이후에는
해당 DB를 조회하는 API에서 기존 토큰을 거부합니다. 사용자 토큰으로 관리자 API에 접근하면 403입니다.
관리자 토큰은 별도 `admin_accounts`에 있으므로 회원 API의 `/api/me`에서는 유효하지 않습니다.
실시간 채팅은 user DB 연결 없이 토큰 서명·만료만 확인합니다.
로그아웃 시 클라이언트가 토큰을 삭제합니다. 서버의 개별 토큰 폐기·재발급 API는
이번 범위에 포함되지 않습니다.

일반 계정의 관리자 로그인과 관리자 계정의 일반 로그인은 모두 거부합니다.

오류 응답은 `{"error": {"code": "...", "message": "..."}}`로 통일합니다.
입력 오류 422, 잘못된 인증 401, 관리자 권한 부족 403, 중복 가입 409,
DB·인증 설정 문제 또는 DB 요청 실패 503을 반환합니다. 요청 본문·SQL·접속 비밀정보는
오류 응답에 포함하지 않습니다.

## 최초 관리자 생성

가입키가 있으면 기존 관리자 계정이 없어도 웹에서 첫 관리자 계정을 만들 수 있습니다.
가입을 마치면 `/login`에서 새 계정으로 로그인합니다.

DB 접근 권한이 있는 운영 담당자는 마이그레이션 적용 후 `backend/`에서 서버 명령으로도
계정을 생성할 수 있습니다. 프로그램은 터미널에서 관리자 비밀번호를 두 번 입력받습니다.

```powershell
python -m admin.create_admin operator admin@example.com
```

## 검증

테스트는 공용 DB에 연결하지 않고 임시 SQLite DB에 SQL을 직접 실행합니다.
운영 MySQL/MariaDB의 실제 연결·collation 동작은 별도 통합 확인이 필요합니다.

```powershell
python -m ruff check .
python -m ruff format --check .
python -m mypy app
$env:PYTHONPATH='.'
python -m pytest tests -q
```

참고: [FastAPI 비밀번호 해시·JWT 안내](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/),
[SQLAlchemy 연결·트랜잭션 안내](https://docs.sqlalchemy.org/en/20/core/connections.html).
