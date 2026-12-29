# 관리자 방송 생성 연결 — PLAN

- 위험도: R2 | 담당: 이자연 | 상태: 승인
- 근거: PR #162 후속 항목. 사용자 요청으로 명시된 연결 계약을 적용한다.

## 1. 목적과 범위
- 목적: 관리자 방송 목록 화면에서 Live 방송 생성 API를 호출한다.
- 조회 화면이 쓰는 채널·카테고리 API를 폼 선택지에 사용한다.
- 제외 범위: Live API·DB·권한 계약 변경, Jenkins 배포, 실제 방송 송출 제어.

## 2. 변경 계약 · 인수 조건 (AC)
- API: `POST /api/live/broadcasts`, 관리자 Bearer 토큰과 `title`, `channel_id`, `category_id` 전송.
- AC-01: 필수 값을 입력하면 201 응답의 `route_key`로 방송 상세 화면을 연다.
- AC-02: 로그인·입력·서버 오류를 화면에 보여주고 중복 제출을 막는다.
- AC-03: 목록·상세·채팅은 기존 Live API 주소와 `{ items: [...] }` 계약을 유지한다.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일: 관리자 console API·화면·API 테스트, 이 PLAN·REVIEW, `PLAN.md`, `SPEC.md`.
- 검증 명령: `frontend/`에서 `npm run test`, `npm run build`.
- 복구: 화면·API 유틸 변경만 되돌리면 기존 목록 화면으로 복귀한다. DB 변경은 없다.

## 후속 수정
- 배포된 User 채널 API가 404를 반환한다. Live 생성과 같은 카탈로그를 읽는 GET /api/live/broadcasts/options를 추가한다.
- Live를 먼저 배포한 뒤 프론트를 배포한다. DB 스키마와 기존 API는 유지한다.
