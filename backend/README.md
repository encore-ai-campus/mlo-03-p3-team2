# Enshora Backend (`main`)

`backend/` 아래 각 폴더는 독립적인 FastAPI 서비스입니다. 루트에는 공용 `requirements.txt`나 `.env`를 두지 않고, **각 서비스 폴더가 자신의 `requirements.txt`와 `.env`(`.env.example`)를 독립 관리**합니다.

## 서비스 구성

| 폴더 | 역할 | 기본 포트 | 배포 위치 | 진입점 | 상태 |
|---|---|---|---|---|---|
| `user/` | 이용자 핵심 API (회원·카탈로그·상품·장바구니/주문·크롤러 내부 API) | `8000` | 메인 FastAPI 서버 | `user.main:app` | 배포 완료 · 개발·검증 중 (`enshora_user`) |
| `admin/` | 관리자 인증·대시보드·목록 조회본·파이프라인·통계·보안 API | `8100` | 메인 FastAPI 서버 | `admin.main:app` | 배포 완료 · 개발·검증 중 (`enshora_admin`) |
| `video/` | 숏클립·다시보기 API 및 방송 조회본 Kafka 워커 | `8200` | 메인 FastAPI 서버 | `video.main:app` | 배포 완료 · 개발·검증 중 (`enshora_video`) |
| `live/` | 방송·좋아요·채팅(REST/WS)·스튜디오·녹화 업로더 API | `8000` | 라이브 전용 서버(`mediamtx-01`) | `live.main:app` | 배포 완료 · 개발·검증 중 (`enshora_live`) |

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
python -m pytest admin/tests -q
python -m pytest video/tests -q
python -m pytest live/tests -q
```
