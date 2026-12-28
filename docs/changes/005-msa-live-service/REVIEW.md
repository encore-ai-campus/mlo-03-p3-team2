# 005 Live 서비스 Phase 1 검증 결과

- [PLAN](PLAN.md) · `feat/live-api-phase1` · AC-01 통과. AC-02와 AC-03은 DB 분리·배포 단계에서 검증한다.

## 구현 범위
- `backend/live/`에 독립 FastAPI를 구성했다. User·Video Python 모듈을 가져오지 않는다.
- 방송 목록·검색·상세·생성, 좋아요, REST·WebSocket 채팅, 스튜디오 조회·세션 시작·수정·종료를 구현했다.
- 신규 방송은 `title`, `channel_id`, `category_id`가 필요하다. `route_key`를 `uuid4().hex`로 발급해 INSERT 한 번으로 저장한다. 내부 숫자 `id`는 DB가 발급한다.
- 공유 DB에는 기본값 `DB_READ_ONLY=true`를 적용했다. 쓰기 API는 503을 반환하고 채팅은 읽기만 허용한다.
- User 코드, 실제 `.env`, 기존 DB 데이터·스키마, HAProxy·Jenkins·VM 설정은 변경하지 않았다.

## 검증
- `backend/`에서 `python -m ruff format --check user admin video live`와 `python -m ruff check user admin video live` 통과.
- `python -m pytest live/tests -q` 12개, `python -m pytest user/tests -q` 10개 통과. Starlette가 테스트용 httpx 사용에 대한 지원 중단 예정 경고를 출력했다.
- SQLite에서 User 회원가입·로그인 후 발급된 JWT로 Live 좋아요와 WebSocket 채팅 전송을 확인했다.
- 신규 UUID 경로의 상세·채팅 조회, 스튜디오 세션 시작, 검색 결과의 `broadcast_key`와 기존 숫자 경로를 검증했다.
- 프론트 `chatSocket.test.js` 3개 통과. 실제 브라우저 연동은 후속 작업이다.
- 로컬 Uvicorn에서 헬스 경로 3개, 방송 목록·검색·스튜디오 목록 모두 200을 확인하고 종료했다.
- 공유 MariaDB에 방송·세션이 없어 상세 조회와 쓰기 흐름은 v2 스키마와 시드를 적용한 메모리 SQLite에서 검증했다.

## 남은 작업과 복구
- 프론트는 생성 폼에 채널과 카테고리를 추가하고 방송 URL에 응답의 `route_key`를 사용해야 한다. 방송 유형과 실제 송출 상태·동시 시청자 수를 구분해야 한다.
- 채팅은 단일 워커 기준이다. 방송 생성·세션 제어의 권한 정책은 운영 공개 전 확정한다.
- 기존 세션 시작은 즉시 `publishing`을 기록한다. 실제 수신 확인과 녹화는 MediaMTX 연동 때 적용한다.
- 운영 라우팅을 전환하지 않았으므로 Live 실행을 중단하면 기존 User 서비스가 그대로 유지된다.
