# 관리자 공지 전송·실시간 채팅 수신 — PLAN

- 위험도: R3 | 담당: 이세훈 | 상태: 운영 배포 · 공지 전송·내리기 확인 완료 | 공유: 이자연(관리자 화면), 전희정(시청자 채팅 화면·계약)
- [015-admin-live-publisher](../015-admin-live-publisher/PLAN.md)에서 남긴 "관리자 채팅 전송 API" 후속 작업이다.

## 1. 목적과 범위
- 목적: 관리자가 방송 상세에서 채팅을 실시간으로 보고, 보낸 공지가 시청자 화면에 새로고침 없이 표시되게 한다.
- 공지는 방송당 하나이며 새로 보내면 이전 공지를 덮어쓰고, 내리면 비운다. 채팅 메시지로 저장하지 않으므로 채팅 수 집계에 들어가지 않는다.
- 제외 범위: 공지 이력, 관리자의 일반 채팅 작성, 채팅 삭제·차단, 다시보기·숏클립 화면.

## 2. 변경 계약 · 인수 조건 (AC)
- API: `PUT /api/live/broadcasts/{route_key}/notice`, Admin 토큰 필수(`require_admin`), 라이브 방송만 허용.
  - 요청·응답: `{"body": "공지 내용"}` (앞뒤 공백 제거 후 1~60자)
- API: `DELETE /api/live/broadcasts/{route_key}/notice`, 같은 권한으로 공지를 비우고 204를 반환한다.
  - 공통 오류: 401 인증 실패, 404 없는 방송·라이브 아님, 422 입력 오류, 503 Admin 확인 불가·읽기 전용
- WebSocket(`/chat`): 공지 저장 후 `{"type": "notice", "body": "..."}`를 접속자에게 보낸다. 내리면 `body`는 `null`이다. `ready`에는 현재 공지 `notice`(없으면 `null`)를 추가해 재접속 때도 맞춘다.
- DB: 스키마 변경 없음. 기존 `broadcasts.notice_text`를 수정한다.
- 관리자 화면: 토큰 없이 읽기 전용으로 WebSocket에 접속한다(Admin 토큰은 회원 인증용이 아님). 접속·재접속마다 최근 60개를 다시 조회해 메시지 `id`로 중복을 제거한다.
- 관리자 화면: 전송 성공 시 입력창을 비우고, 실패 시 입력을 유지하며 오류를 표시한다. 종료된 방송은 전송만 막고 내리기는 허용한다.
- 관리자 화면: 현재 공지 상자에 `내리기` 버튼을 둔다. 내린 문구는 작성란이 비어 있으면 다시 채운다. 입력 중 미리보기는 제거한다.
- 시청자 화면: 기존 공지 영역의 내용을 `ready`·`notice` 이벤트로 갱신한다.
- AC-01: 관리자가 공지를 보내면 접속 중인 시청자와 관리자 화면의 공지가 새로고침 없이 바뀐다.
- AC-02: 나중에 들어오거나 재접속한 시청자도 마지막 공지를 본다.
- AC-03: 시청자 채팅이 관리자 화면에 실시간으로 한 번씩만 표시되고, 재접속 후 끊긴 동안의 메시지도 최근 60개 안에서 보인다.
- AC-04: 토큰이 없거나 회원 토큰이면 공지가 저장·전송되지 않는다.
- AC-05: 공지를 내리면 접속 중인 시청자와 관리자 화면에서 바로 사라진다.
- AC-06: 기존 회원 채팅·비회원 읽기 동작은 그대로다.

## 3. 수정 파일 · 검증 · 복구
- 백엔드: `backend/live/chat/{router,repository}.py`, `backend/live/application.py`(CORS 메서드), `backend/live/tests/test_live_api.py`
- 프론트: `features/chat/api/chatSocket.js`(+테스트), `features/chat/hooks/useChatMessages.js`, `features/live/components/BroadcastPlayer.vue`, `features/admin/api/console.js`(+테스트), `pages/AdminBroadcastPage.vue`
- 문서: 완료 후 `REVIEW.md`, `SPEC.md`의 Live API 설명, 루트 `PLAN.md` 색인 (루트 문서는 수정 전 내용 보고)
- 검증: `AGENTS.md` 5장 백엔드·프론트 명령 + `backend/`에서 `python -m pytest live/tests -q` + 관리자·시청자 화면 동시 확인
- 호환성: 이벤트·필드 추가만 있어 기존 시청자 화면은 새 이벤트를 무시한다. Live를 먼저, 프론트를 나중에 배포한다.
- 위험: 접속자 목록이 메모리에 있으므로 실시간 전달은 현재처럼 Live 단일 워커를 전제로 한다.
- 복구: 프론트 → Live 순서로 이전 버전으로 되돌린다. 스키마 복구는 없으며, 이미 저장된 공지는 기존 화면에도 그대로 표시된다.
