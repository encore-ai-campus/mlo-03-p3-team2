# 라이브 현재 시청자 수 표시 — PLAN

- 위험도: R2 | 담당: 이세훈 | 상태: [구현·로컬 검증 완료 · 운영 확인 필요](REVIEW.md) | 공유: 이자연(홈·재생 화면)

## 1. 목적과 범위
- 목적: 썸네일과 재생 화면의 `LIVE` 옆에 지금 보고 있는 시청자 수를 `1,840 시청`처럼 표시한다.
- 방법: 이용자 화면이 이미 맺는 채팅 연결을 방송별로 센다. Live는 워커가 하나라 메모리의 연결 목록만으로 셀 수 있다.
- 제외 범위: 누적 시청자 수([037](../037-live-watch/PLAN.md)), Kafka `enshora.live.viewer.v1` 발행, 최고 동시 시청자 저장, 관리자 화면 표시, 같은 사람의 여러 탭 구분.

## 2. 변경 계약
- **셈 기준**: 열린 라이브 재생 화면 하나를 1명으로 센다. 비로그인과 상시 반복 라이브를 포함하고, 썸네일 미리보기는 채팅에 연결하지 않으므로 세지 않는다.
- **관리자 제외**: 채팅 연결의 첫 메시지에 `is_viewer`(기본 `true`)를 추가한다. 관리자 방송 화면이 쓰는 `isReadOnly` 연결은 `false`를 보낸다. 채팅과 공지는 지금처럼 받는다.
- **채팅 WebSocket**: `{"type": "viewers", "count": 3}` 메시지를 추가한다. 시청자가 들어오거나 나가면 1초 동안 모아 한 번 보낸다.
- **방송 목록**: `GET /api/live/broadcasts`의 각 방송에 `viewer_count`를 추가한다. 상세·스튜디오 응답은 바꾸지 않는다.
- **화면**
  - 홈 상단 배너와 라이브 카드: 목록의 `viewer_count`를 쓴다. 이미 10초마다 새로 받는다.
  - 재생 화면: 채팅 연결로 받은 수를 쓴다. 방송이 재생 중(`LIVE`)일 때만 보여 준다.
  - 0명이면 `0 시청`으로 보여 준다.
- **홈 정렬**: 지금처럼 `view_count` 순서를 유지한다. 현재 시청자 수로 정렬하면 10초마다 카드 위치가 바뀔 수 있다.
- DB·Kafka·환경변수·인프라 변경: 없음

## 3. 인수 조건
- AC-01: 브라우저 두 개로 같은 방송을 열면 재생 화면에 2명이 표시되고, 하나를 닫으면 3초 안에 1명이 된다.
- AC-02: 홈 배너와 라이브 카드에 같은 수가 12초 안에 표시되고, 아무도 없으면 `0 시청`이 나온다.
- AC-03: 관리자 방송 화면을 열어도 수가 늘지 않고, 관리자 화면의 채팅·공지는 그대로 동작한다.
- AC-04: 썸네일 미리보기는 수를 늘리지 않는다.
- AC-05: Live를 재시작하면 열려 있던 화면이 다시 연결되면서 수가 돌아온다.

## 4. 수정 파일 · 검증 · 복구
- 수정 파일: `backend/live/chat/`(`router.py`, `schemas.py`), `backend/live/broadcast/`(`router.py`, `schemas.py`), `backend/live/tests/`, `frontend/src/features/chat/`(`api/chatSocket.js`, `hooks/useChatMessages.js`), `frontend/src/features/live/`(`data/broadcastCatalog.js`, `components/`의 `LiveBadge`·`BroadcastCard`·`HeroCarousel`·`BroadcastPlayer`), `frontend/src/pages/HomePage.vue`, `frontend/src/styles/style.css`
- 검증: AGENTS.md 5장의 백엔드·프론트 명령, 로컬 Live API와 브라우저로 위 인수 조건 확인
- 배포: `live` → `frontend` 순서를 권장한다. 프론트가 먼저 배포되면 그동안 수가 `0 시청`으로 나온다. Live 재시작 때 채팅이 잠시 끊기므로 송출 중인 방송이 없을 때 한다.
- 위험: 인터넷이 갑자기 끊긴 시청자는 서버가 연결 종료를 알아챌 때까지 잠시 더 세어진다.
- 복구: PR을 되돌린다. 저장하는 데이터가 없다.
