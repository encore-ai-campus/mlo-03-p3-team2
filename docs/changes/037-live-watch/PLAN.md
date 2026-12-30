# 037 — 라이브 시청 기록·방송 조회 — PLAN

- 위험도: R3 (Live DB 테이블·Kafka 토픽·운영 커넥터 변경) | 담당: 이세훈 | 상태: [로컬 구현·검증 완료 · 운영 반영 대기](REVIEW.md)
- 관련: [#245](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/245) | 공유: 이자연(집계·메시지 형식), 조경호(운영 Kafka·커넥터)

## 1. 목적과 범위
- 목적: 누적 시청자 수와 전환율(`결제 완료 주문 수 ÷ 누적 시청자 수`)을 계산할 수 있게 시청을 1건씩 남긴다. 관리자 대시보드가 방송을 이름과 기간으로 찾을 수 있게 조회 API를 제공한다.
- 제외 범위: Admin 집계·화면(이자연), 현재 시청자 수(`enshora.live.viewer.v1`), 순 시청자 수, 다시보기·숏클립·상시 반복 라이브, 기록 보존 기간, 준비 중 방송 표시, 상시 반복 라이브 제거와 구분값.

## 2. 변경 계약
### 2-1. 시청 기록
흐름: `영상 첫 재생 → Live API → broadcast_watches 1행 추가 → Debezium → 새 토픽 → Admin 집계`

- **API**: `POST /api/live/broadcasts/{route_key}/watches`, 본문 `{"browser_id": "<UUID>"}`, 로그인 불필요
  - 저장했거나 제외했으면 `204`, 없는 방송은 `404`, 잘못된 본문은 `422`
  - 진행 중인 방송(`started_at` 있음, `ended_at` 없음)만 저장하고, `video_url`이 `/media/live-loops/`로 시작하면 제외한다.
- **5분 기준**: 같은 `browser_id`가 같은 방송에 5분 안에 저장한 기록이 있으면 제외한다. 마지막으로 저장된 시각부터 재며, 제외된 접속은 시간을 늘리지 않는다.
- **테이블 `broadcast_watches`**: `id`, `broadcast_id`(FK), `browser_id`(CHAR 36), `watched_at`, `created_at`, `updated_at`, 인덱스 `(broadcast_id, browser_id, watched_at)`
- **저장 방식**: 일반 `SELECT`로 확인한 뒤 `INSERT`한다. 한 행을 갱신하지 않으므로 #236 같은 행 잠금 대기를 피한다. 같은 브라우저의 요청 두 개가 동시에 오면 드물게 2건이 될 수 있다.
- **화면**: `browser_id`는 처음 한 번 만들어 `localStorage`에 둔다. 플레이어에서 영상이 처음 재생될 때 한 번 보내고, 자동 재연결과 미리보기에서는 보내지 않는다. 요청이 실패해도 시청은 계속된다.
- **토픽 `enshora.live.watch.v1`**: 메시지 1건은 시청 1건이다. 키 `id`, 파티션 2, `delete` 7일. 브라우저 ID는 커넥터의 `column.exclude.list`로 빼고 보낸다.

```json
{"op": "c", "before": null, "after": {"id": 1, "broadcast_id": 4412, "watched_at": 1798607001000000}}
```

- `viewer.v1`은 현재 접속자 수, `watch.v1`은 시청 1건이다. 이 구분을 Kafka 문서에 적는다.
- `watched_at`은 UTC 기준 마이크로초이며, `created_at`·`updated_at`도 함께 나간다. 같은 메시지가 다시 올 수 있으므로 Admin은 `id`로 중복을 거른다.

### 2-2. 방송 조회
- **API**: `GET /api/live/broadcasts/history`, 로그인 불필요(이미 공개된 방송 정보만 제공)
  - 조건: `title`(부분 일치), `start_date`·`end_date`(KST 날짜, 양 끝 포함), `limit`(기본 20, 최대 100), `offset`. 모두 선택이며 시작일이 종료일보다 늦거나 날짜가 2000~2099년을 벗어나면 `422`. 제목은 200자까지 받고 `%`·`_`도 글자 그대로 찾는다
  - 응답: `{"total": 2, "items": [{"id", "route_key", "title", "started_at", "ended_at"}]}`. `total`은 페이지와 관계없이 조건에 맞는 전체 건수다.
- 기간은 `started_at` 기준이며 최근 시작 순으로 준다. 시작 전 방송과 상시 반복 라이브는 제외하고, 진행 중인 방송은 `ended_at`이 `null`이다.
- DB·Kafka 변경은 없다.

## 3. 인수 조건
- AC-01: 진행 중인 방송을 재생하면 1건 저장되고 토픽에도 1건 나온다. 메시지에 `browser_id`가 없다.
- AC-02: 5분 안에 새로고침하면 늘지 않고, 5분이 지난 뒤에는 1건 늘어난다. 다른 브라우저는 따로 센다.
- AC-03: 자동 재연결, 홈 미리보기, 반복 라이브, 시작 전·종료된 방송은 저장되지 않는다.
- AC-04: 기록 API가 실패해도 영상과 채팅은 정상 동작한다.
- AC-05: 커넥터 변경 뒤에도 방송·채팅·좋아요 CDC가 계속 나온다.
- AC-06: 이름·기간을 따로 또는 함께 넣어 조회할 수 있고, `total`이 전체 건수와 같다.
- AC-07: KST 자정 앞뒤에 시작한 방송이 올바른 날짜로 조회되고, 시작 전 방송과 반복 라이브는 나오지 않는다.

## 4. 작업 순서
1. 토픽 이름·메시지 형식·집계 역할(이자연)은 #245에서 확정했다. 운영 Kafka·커넥터 변경은 조경호의 의견을 확인한다.
2. 방송 조회 API·테스트를 먼저 만든다. 이어서 시청 기록의 Live 스키마·API·테스트, 프론트 호출·테스트, 토픽 스크립트·커넥터 예시·Kafka 문서를 작성한다.
3. 운영 반영(각 단계 전 작업자 승인): 테이블 생성 → 토픽 생성 → 커넥터 설정 백업·변경 → `live`·`frontend` 배포. 상세 절차는 [ROLLOUT](ROLLOUT.md)을 따른다.
   - 커넥터를 API보다 먼저 바꾼다. 나중에 바꾸면 그 전에 저장된 기록은 토픽에 나오지 않는다.
4. 시험 방송으로 인수 조건을 확인하고 `REVIEW.md`, `SPEC.md`, 루트 `PLAN.md`를 갱신한다.

## 5. 수정 파일 · 검증 · 복구
- 수정 파일: `backend/live/sql/`(`001_schema.sql`, 운영 반영용 `005_broadcast_watches.sql`), `backend/live/broadcast/`, `backend/live/tests/`, `backend/live/sync/connector.example.json`, `frontend/src/features/live/`(`api/liveBroadcasts.js`, `hooks/useLiveStream.js`), `infra/kafka/create-topics.sh`, `docs/kafka/`
- 검증: AGENTS.md 5장의 백엔드·프론트 명령, `bash -n infra/kafka/create-topics.sh`, 위 인수 조건
- 호환성: 새 테이블·API·토픽만 추가하며 기존 응답과 메시지는 바꾸지 않는다.
- 위험: 커넥터 하나가 Live 토픽을 모두 보내므로 설정 오류 시 방송·채팅·좋아요 CDC도 멈춘다. 진행 중인 방송이 없을 때 바꾸고 바로 상태를 확인한다.
- 복구: `frontend` → `live` 순으로 이전 버전으로 되돌리고, 커넥터는 백업한 설정으로 복원한다. 테이블과 토픽은 남겨도 기존 기능에 영향이 없다.
