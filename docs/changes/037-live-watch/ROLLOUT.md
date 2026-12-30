# 037 — 테이블·토픽·커넥터 운영 반영 절차

- 상태: **1~4단계 완료(2026-12-30)** | 위험도: R4 | 단계마다 작업자가 승인한 뒤 실행한다.
- 순서: 테이블 → 토픽 → 커넥터 → PR 병합(배포). 앞 단계 확인이 끝나야 다음으로 넘어간다.

## 0. 현재 상태 (2026-12-30, 읽기만 해서 확인)
- DB `192.168.0.169`: MariaDB 10.11.14, binlog `ROW`/`FULL`. `broadcast_watches` 없음, `broadcasts.id`는 `BIGINT UNSIGNED`
- Kafka `192.168.0.180:9092`: `enshora.live.watch.v1` 없음. `auto.create.topics.enable=true`, 자동 생성 시 파티션 1개
- 커넥터 `enshora-live-mariadb-source`: Debezium 3.8.0, 커넥터·task 모두 RUNNING. 저장소 예시와 다른 것은 이번에 추가할 설정과 접속 정보뿐

**시작 전 확인**: 조경호의 의견, 진행 중인 스튜디오 방송 0건, 커넥터·task RUNNING

## 1. 테이블
- 실행: `enshora_live`에 `backend/live/sql/005_broadcast_watches.sql` 적용. 기존 테이블의 데이터와 구조는 바꾸지 않는다.
- 확인: `SHOW CREATE TABLE`이 SQL 파일과 같고 행이 0건이다. 커넥터가 RUNNING이고 `schema-changes.enshora-live`에 `broadcast_watches`가 기록됐다. **기록이 없으면 3단계로 가지 않는다.**
- 복구: 기존 코드는 이 테이블을 쓰지 않으므로 그대로 둔다.
- 결과(2026-12-30): 빈 테이블 생성, 구조 일치, 0행. 스키마 이력 offset 357에 기록됐고 1분 뒤에도 커넥터·task RUNNING

## 2. 토픽
- 실행: `enshora.live.watch.v1`만 만든다. 파티션 2, 복제 1, `cleanup.policy=delete`, `retention.ms=604800000`
- 확인: 위 설정과 같고 메시지가 0건이다.
- 커넥터보다 먼저 만든다. 나중에 만들면 첫 메시지 때 파티션 1개로 자동 생성된다.
- 복구: 빈 토픽이므로 그대로 둔다.
- 결과(2026-12-30): 파티션 2, 복제 1, `delete`, 7일로 생성. 메시지 0건, 다른 토픽 변화 없음

## 3. 커넥터
1. 현재 설정을 저장소 밖에 백업한다. DB 비밀번호가 들어 있으므로 출력하거나 커밋하지 않는다.
2. 현재 설정에 `connector.example.json`의 아래 값만 더한다. 예시 파일로 통째로 덮어쓰지 않는다.
   - `table.include.list`, `transforms`에 `broadcast_watches` 추가
   - `column.exclude.list`와 `transforms.broadcast_watches.*` 4개 추가
3. Connect의 설정 검사(`config/validate`)에서 오류 0건을 확인한 뒤 `PUT /connectors/enshora-live-mariadb-source/config`로 적용한다. 커넥터가 재시작되는 동안 Live CDC가 잠시 멈췄다가 저장된 위치부터 이어진다.
4. 확인
   - 커넥터·task가 RUNNING이고, 1분 뒤에도 유지된다.
   - 종료된 방송으로 시험 기록 1건을 넣으면 `watch.v1`에 1건이 나온다. 키는 `id`, `op`는 `c`이고 `browser_id`가 없다.
   - 시험 기록을 지운다. 이때 `op="d"` 메시지도 나오지만 집계는 `c`만 세므로, 시험 기록의 `id`를 이자연에게 알려 제외한다.
- 복구: task가 FAILED이거나 확인이 실패하면 백업한 설정을 다시 `PUT`하고 RUNNING을 확인한다. **커넥터 삭제나 오프셋 초기화는 하지 않는다.**
- 결과(2026-12-30): 설정 검사 오류 0건, 적용 뒤 약 50초 동안 커넥터·task RUNNING. 시험 기록 `id=1`이 `op="c"`로 1건 나왔고 `browser_id`는 없었다. 시험 기록은 지웠고(`op="d"` 1건) 테이블은 0행이다. 집계에서 `id=1`은 제외해도 된다.
  - 확인 스크립트의 버그로 백업 설정이 한 번 자동 복원돼 같은 설정을 다시 적용했다. 복원 절차도 정상 동작했다.
  - 진행 중인 방송이 없어 적용 뒤 채팅·좋아요의 새 메시지는 아직 보지 못했다. 배포 뒤 방송 4413에서 정상 발행을 확인했다.

## 4. 배포
- PR을 `live`·`frontend` 라벨로 병합한다. 두 배포는 순서가 정해져 있지 않다. 화면이 먼저 올라가면 기록 요청만 실패하고 시청에는 영향이 없다.
- 확인: 시험 방송을 열면 DB와 토픽에 1건씩 생긴다. 5분 안 새로고침과 홈 미리보기는 늘지 않는다. 채팅·좋아요 토픽도 계속 나온다. `/history`가 운영 DB에서 정상 조회된다.
- 복구: 이전 버전을 다시 배포한다. 테이블·토픽·커넥터는 그대로 두어도 된다.
- 결과(2026-12-30): [PR #283](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/283) 병합 후 방송 4413에서 시청 21건이 DB와 토픽에 일치했다. 채팅·좋아요 발행과 `/history`도 정상이다. 상세는 [REVIEW](REVIEW.md)에 있다.
- 완료 뒤 `REVIEW.md`에 결과를 적고, `SPEC.md`와 루트 `PLAN.md`는 바꿀 내용을 보고한 뒤 갱신한다.
