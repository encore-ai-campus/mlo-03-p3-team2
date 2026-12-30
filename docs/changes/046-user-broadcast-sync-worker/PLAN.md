# User 방송 조회본 동기화 워커 복구 — PLAN

- 위험도: R3 (Kafka 소비자·Jenkins 배포), R4 (운영 DB 보정) | 담당: 전희정·조경호 | 관련 이슈: [#294](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/294)
- 상태: 운영 DB 보정 완료 · 워커 기동 대기

## 1. 목적과 범위
- **목적**: `enshora.live.broadcast.v1` 및 방송 상품 연결 토픽을 User 워커가 소비하도록 배포해 `enshora_user` 조회본을 Live와 일치시킨다.
- **배경**: User 워커 코드는 있으나 운영 systemd/Jenkins 등록이 없고, 기존 조회본의 `source_partition` 값 때문에 다른 파티션 이벤트에서 워커가 종료된다.
- **제외 범위**: User API 계약·DB 스키마 변경, Live/Video 워커 변경, 운영 데이터 삭제는 포함하지 않는다.

## 2. 변경 계약 · 인수 조건 (AC)
- `backend/user/sync/broadcast_catalog.py`의 이벤트 처리 계약은 유지한다.
- `infra/jenkins/backend/enshora-user-broadcast-sync.service`: User 앱 가상환경에서 `python -m user.sync.broadcast_catalog`를 실행하는 상시 systemd 유닛을 추가한다.
- `infra/jenkins/backend/Jenkinsfile`: 기존 API 배포와 함께 유닛을 두 FastAPI 서버에 설치·활성화·재시작하고 상태를 검사한다. Kafka 브로커 환경변수 존재도 배포 전에 확인한다.
- `infra/jenkins/README.md`: User 워커 배포 및 운영 확인 절차를 기록한다.
- **최초 기동 순서**: 두 서버의 워커 중지, 승인된 DB 보정, Kafka 재생 조건을 확인한 뒤 각 서버에 `/srv/fastapi/broadcast-sync-ready`를 만들고 슬롯별 배포를 진행한다.
- **운영 데이터 보정**: 방송 토픽은 2개 파티션이므로 `broadcast_catalog`에서 `source_offset = -1 AND source_partition = 0`인 4,405건만 대상으로 한다. 연결 토픽은 운영 Kafka에서 파티션 0 하나를 확인했다.
- **실행 확인**: 두 서버의 워커 중지와 Kafka 오프셋을 재확인하고, 트랜잭션 안에서 대상 ID와 기존 값이 백업과 일치하는지 확인한다. `source_partition`을 `NULL`로 바꾸고 보정 건수 검증 후 커밋한다. 예상과 다르면 롤백한다.
- **AC-01**: 두 서버의 워커가 `active`이며 Kafka 그룹 `enshora-user-broadcast-catalog-v1`이 `STABLE`, 지연 0이다.
- **AC-02**: 이슈 기준 누락 방송·연결 및 Live에서 삭제된 방송·연결 잔존 건수가 모두 0이다.
- **AC-03**: 새 방송과 상품 연결이 User 조회본에 반영되고 해당 상품을 장바구니에 담을 수 있다.

## 3. 호환성 · 검증 · 복구
- **호환성**: 기존 nullable `source_partition` 및 `(partition, offset)` 멱등 비교를 사용한다. 토픽 보관 기간 내 이벤트를 처음부터 소비하며 DB 반영 후 Kafka 오프셋을 커밋한다.
- **사전 확인**: 12월 29일 적재 기록에서 파티션 0의 유입 경위를 확인한다. 두 조회본의 파티션·오프셋 분포, 두 토픽의 파티션별 보관 범위, 그룹 커밋 유무, Jenkins 운영 환경변수를 확인한다.
- **재생 조건**: 기존 그룹 커밋이 없고 불일치를 해소할 이벤트가 남아 있으면 가장 오래된 가용 오프셋부터 소비한다. 기존 커밋이 있으면 그 위치부터 필요한 이벤트를 다시 읽을 수 있는지 확인한 뒤 기동한다.
- **재생으로 복구할 수 없는 경우**: 자동 기동을 보류하고 `backend/user/sql/005_bootstrap_live_catalog.sql`을 기준으로 별도 복구 계획을 작성한다. Live 쓰기 중지 후 CDC 반영 완료, 빈 조회본에 스냅샷 적재, 같은 시점의 파티션별 끝 오프셋에서 소비 재개를 포함한다.
- **검증**: Jenkinsfile의 원격 셸 문법을 확인하고, 백엔드 수정 시 AGENTS.md 5장의 전체 백엔드 검증을 실행한다. 격리 환경에서 파티션 1 이벤트와 삭제 이벤트가 DB에 반영되고 오프셋이 커밋되는지 확인한 뒤 운영에서 AC-01~03을 검증한다.
- **롤백**: 두 서버의 준비 파일을 제거하고 `systemctl disable --now enshora-user-broadcast-sync.service`로 워커를 중지한다. 재생 전 보정 실패 시 대상 행 메타데이터를 복원한다. 재생이 시작된 뒤에는 워커를 중지한 상태에서 백업 기준으로 영향 범위를 확인한 뒤 복구한다.
- **승인 경계**: 계획 확인 후 코드·배포 설정을 구현한다. 운영 DB 보정은 대상 건수와 백업 검증을 공유하고 작업자의 별도 명시 승인을 받은 뒤 수행한다.
