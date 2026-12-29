# Live 쓰기 전환 — REVIEW

- [PLAN](PLAN.md) · 2026-12-29 확인 · Live 쓰기 운영 전환 완료. 스튜디오 세션과 Admin 집계 확인은 남아 있다.

## 적용
- 채널 3개와 카테고리 `food`를 `enshora`·`enshora_live`에 같은 ID로 등록했다. 전환 직전 방송 관련 6개 테이블은 양쪽 모두 0건이었다.
- PR 157을 Jenkins live #12·#13으로 배포해 `DB_READ_ONLY=false`를 적용했다.
- HAProxy에서 `/api/live/*` 전체를 Live로 보내고 User의 기존 쓰기 경로를 410으로 차단했다.

## 인수 조건
| AC | 결과 | 확인 내용 |
| --- | --- | --- |
| AC-01 | 일부 통과 | 외부에서 관리자 방송 생성 201, 회원 웹소켓 채팅 송수신, 좋아요 200. `enshora_live`에 각 1건, `enshora`는 0건. 세션 시작·종료는 미확인 |
| AC-02 | 통과 | 미로그인·잘못된 토큰의 방송 생성 401, 미로그인 세션 시작 401, User 기존 쓰기 5개 410 |
| AC-03 | 일부 통과 | 방송·채팅·좋아요 이벤트가 `enshora_live`에서 각 1번만 발행됨. Admin 집계에는 미반영 |

- 확인 시점에 Live 로그의 오류는 0건이고 CDC 커넥터는 RUNNING이었다.

## 남은 작업
- **Admin 집계(이자연)**: `admin_realtime_offsets`가 0건이고 방송·주문 토픽에 커밋된 오프셋이 없다. 컨슈머 그룹 `enshora-admin-realtime-v1`은 `PreparingRebalance`였다. `.167`·`.168`의 Admin Kafka 컨슈머(`backend/admin/realtime/worker.py`) 로그 확인이 필요하다.
- **관리자 방송 조회(이자연)**: `frontend/src/features/admin/api/console.js`의 주소를 Live로 바꾼다. 기존 주소는 `enshora`를 조회해 새 방송이 보이지 않는다.
  - 목록 `GET /api/broadcasts` → `GET /api/live/broadcasts` (응답이 배열에서 `{ "items": [...] }`로 바뀜)
  - 상세 `GET /api/broadcasts/{route_key}` → `GET /api/live/broadcasts/{route_key}`
  - 채팅 `GET /api/broadcasts/{route_key}/chat` → `GET /api/live/broadcasts/{route_key}/chat`
- **'새 방송' 버튼(이자연)**: `frontend/src/pages/AdminHomePage.vue`의 버튼을 `POST /api/live/broadcasts`에 연결한다. 관리자 토큰을 `Authorization: Bearer`로 보내고 `title`·`channel_id`·`category_id`는 모두 필수다.
- **Live 재배포(이세훈)**: PR 158의 기존 경로 호환과 크롤러 연결 API는 아직 운영에 없다. 크롤러 재개 전에 배포하고 HAProxy를 반영한다.
- **테스트 데이터**: `[테스트] Live 쓰기 확인`(방송 ID 2)과 채팅·좋아요 각 1건이 운영에 남아 있다. 작업자 승인 후 정리한다.

## 복구
- 쓰기만 멈추려면 `enshora-live-env`를 `DB_READ_ONLY=true`로 바꿔 재배포한다.
- 라우팅은 `haproxy-01`의 `/etc/haproxy/haproxy.cfg.bak-live-write`로 되돌린다. 이미 쌓인 데이터의 역동기화는 별도 승인을 받는다.
