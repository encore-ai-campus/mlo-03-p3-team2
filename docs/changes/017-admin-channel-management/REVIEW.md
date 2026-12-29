# 관리자 채널(상점) 관리 — REVIEW

- 관련 PLAN: [PLAN.md](PLAN.md) | PR: 없음

## 0. 취소 · 제거 (2026-12-29)
- 제거: 관리자 채널 화면·메뉴·경로, Admin `/api/admin/channels`와 `ADMIN_USER_API_BASE_URL`, User `POST/PATCH /api/channels`, `description`·`banner_url` 필드와 `006_channel_store_profile.sql`.
- 유지: `channels` 테이블, `GET /api/channels`, 채널 상세·팔로우, 상품 쓰기의 관리자 토큰 확인.
- DB: 006 SQL을 운영 DB에 적용했다는 기록은 없다(DB는 직접 조회하지 않음). 이미 적용했더라도 두 컬럼은 nullable이고 현재 코드가 쓰지 않아 그대로 두어도 된다.
- 아래 1~3장은 취소 전 기록이며 배포 전 적용 항목은 더 이상 필요하지 않다.
- 검증: ruff format·check 통과, pytest user 19 · admin 27 · live 34 · video 45 통과, 프론트 테스트 51개와 빌드 통과. 브라우저 화면 확인은 하지 않음.

## 1. 검증 결과
- `npm run build`: 통과. AdminChannelsPage와 채널 API 번들이 생성됐다.
- Python 구문 확인: Admin/User의 변경 Python 7개 파일을 AST로 읽음.
- `python -m ruff format --check user admin`, `python -m ruff check user admin`: 실행 환경에 `ruff` 모듈이 없어 실행하지 못함.
- pytest와 프론트엔드 테스트는 실행하지 않음. User DB 마이그레이션과 Admin↔User 실 API 연동도 실행하지 않음.
- AC-01·AC-02: 코드 구현 완료, 런타임 API·권한 검증 대기. AC-03: 삭제·Admin DB 원본 복제 없음.

## 2. 리뷰 · 보완 내역
- 채널 원본을 `enshora_user`로 유지하고 Admin API는 설정된 User API에 관리자 토큰을 전달한다.
- 소개글·배너 컬럼은 nullable 추가라 기존 채널 행의 데이터 변환은 필요하지 않다.

## 3. 남은 과제 · 공유 사항
- User API 배포 전에 `backend/user/sql/006_channel_store_profile.sql`을 `enshora_user`에서 적용해야 한다.
- Admin 배포 환경의 `ADMIN_USER_API_BASE_URL`을 User API 내부 주소로 설정해야 한다.
- User 백엔드 담당자와 관리자 전용 `POST/PATCH /api/channels` 계약을 공유하고, DB migration 및 운영 API 연결을 확인해야 한다.
