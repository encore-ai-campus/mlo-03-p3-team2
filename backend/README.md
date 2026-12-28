# Enshora Backend (`v2`)

`backend/` 아래 각 폴더는 독립적인 FastAPI 서비스입니다. 루트에는 공용 `requirements.txt`나 `.env`를 두지 않고, **각 서비스 폴더가 자신의 `requirements.txt`와 `.env`(`.env.example`)를 독립 관리**합니다.

## 서비스 구성

| 폴더 | 역할 | 기본 포트 | 배포 위치 | 진입점 | 상태 |
|---|---|---|---|---|---|
| `user/` | 시스템 전반·이용자 핵심 API (홈·라이브·숏클립·다시보기·검색·인증·장바구니/주문·스튜디오) | `8000` | 메인 FastAPI 서버 | `user.main:app` | 운영 구현 (자립형) |
| `admin/` | 관리자 API | `8100` | 메인 FastAPI 서버 | `admin.main:app` | FastAPI 스타터 |
| `video/` | 숏클립·다시보기 API | `8200` | 메인 FastAPI 서버 | `video.main:app` | FastAPI 스타터 |
| `live/` | 방송·좋아요·채팅·스튜디오 API | `8000` | 라이브 전용 서버(단독) | `live.main:app` | Phase 2 독립 DB·CDC 검증 완료 |

## 빠른 실행 (`backend/` 기준)

각 명령은 한 줄씩 실행합니다(PowerShell 5.1 · Bash 공용).

```text
# 1) 서비스별 가상환경 생성 · 활성화 · 의존성 설치 (예: user 서비스)
python -m venv user/.venv
# Windows PowerShell: .\user\.venv\Scripts\Activate.ps1  /  macOS·Linux: source user/.venv/bin/activate
python -m pip install -r user/requirements.txt

# 2) 환경변수 준비
# user/.env.example 을 복사해 user/.env 로 저장한 뒤 값 입력

# 3) 개발 서버 실행
python -m uvicorn user.main:app --reload --port 8000

# 다른 서비스 확인 (live는 단독 서버 :8000 기준, 로컬 동시 실행 시 포트 변경 가능)
python -m uvicorn admin.main:app --reload --port 8100
python -m uvicorn video.main:app --reload --port 8200
# live/.env.example 기준으로 별도 DB와 User API 주소를 설정한 뒤 실행
python -m uvicorn live.main:app --reload --port 8001
```

## 검증

(`ruff`, `pytest`, `httpx`는 별도 설치)

```text
python -m ruff format --check user admin video live
python -m ruff check user admin video live
python -m pytest user/tests -q
python -m pytest live/tests -q
```

## User 전용 DB

- 격리 개발 DB에 `enshora_user`를 준비하고 [전용 DDL](user/sql/003_user_schema.sql)을 적용합니다. 개발 데이터가 필요하면 [전용 시드](user/sql/004_user_demo_seed.sql)를 적용합니다.
- 이번 운영 전환은 빈 DB 시작이 기준입니다. 기존 회원·상품·주문 등 행과 PK·시퀀스를 이관하지 않으며, [이관 SQL](user/sql/005_import_user.sql)과 [시퀀스 대조 SQL](user/sql/007_verify_user_import.sql)은 참고용으로만 보존하고 실행하지 않습니다. 새 채널·카테고리 기준정보만 별도로 준비합니다. 기존 DB를 수정·삭제하지 않습니다.
- User 실행 계정에는 `enshora_user` 권한만 부여합니다. 방송 조회본 설치와 소비자 실행은 [User Kafka 가이드](../docs/kafka/user.md)를 따릅니다.
