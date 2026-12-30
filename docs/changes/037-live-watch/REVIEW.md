# 037 — 라이브 시청 기록·방송 조회 — REVIEW

- 상태: 로컬 구현·검증 완료, 운영은 테이블·토픽·커넥터 반영, 배포 전([ROLLOUT](ROLLOUT.md)) | 계획: [PLAN](PLAN.md)

## 구현
- 방송 조회: `GET /api/live/broadcasts/history`
- 시청 기록: `broadcast_watches` 테이블, `POST /api/live/broadcasts/{route_key}/watches`, 라이브 플레이어의 첫 재생 때 호출
- 발행 준비: `enshora.live.watch.v1` 토픽 스크립트, 커넥터 예시(`browser_id` 제외), Kafka 문서

## 검증
- 백엔드: Ruff 통과, user 30 · admin 49 · video 46 · live 46건 통과
- 프론트: 테스트 77건과 빌드 통과
- 임시 MariaDB 11.4: 신규 스키마와 `005_broadcast_watches.sql`의 테이블 구조가 같고, 005를 두 번 실행해도 오류가 없다. 조회 조건, 5분 기준, 반복 라이브·시작 전·종료 방송 제외를 확인했다.
- 동시 저장: 서로 다른 브라우저 2,000건을 연결 15개로 저장해 누락·교착 0건(약 1,100건/초, p95 18ms, 개발 PC 기준)
- 브라우저: `playing` 이벤트를 세 번 보내도 요청은 1건이고, 미리보기는 0건이다. 다시 열어도 같은 브라우저 ID를 보낸다.

## 코드 검토 (Codex 6.3 Astra Light)
- 고침: 제목의 `%`·`_`를 글자 그대로 검색, 검색어 200자까지 허용, 2000~2099년 밖 날짜는 `422`, 재연결·미리보기 기록 테스트 추가
- 해당 없음: 테이블 추가 때 스키마 이력이 빠지는 문제. 운영 커넥터에 `schema.history.internal.store.only.captured.tables.ddl` 설정이 없다.

## 남은 확인
- API는 운영 MariaDB 10.11과 실제 송출 영상으로는 확인하지 않았다.
- 토픽 발행은 시험 기록 1건으로 확인했다. 적용 뒤 방송·채팅·좋아요 CDC(AC-05)는 시험 방송으로 확인한다.
- 운영 반영은 PLAN 4장의 순서를 따르며 단계마다 작업자 승인을 받는다. 끝나면 `SPEC.md`와 루트 `PLAN.md`를 갱신한다.
