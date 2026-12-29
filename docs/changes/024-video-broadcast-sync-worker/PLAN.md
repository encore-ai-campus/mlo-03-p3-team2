# Video 방송 조회본 동기화 워커 등록 · 배포 반영 — PLAN

- 위험도: R3 (Kafka 소비자 워커 · Jenkins 배포 설정) | 작성·담당: 조경호 | 관련 이슈: [#230](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/230)

## 1. 목적과 범위
- **목적**: 운영 `video` 서비스(`fastapi-01`·`fastapi-02`)에서 `enshora.live.broadcast.v1`을 구독하는 상시 워커(`enshora-video-broadcast-catalog-v1`)를 자동 배포·실행해 `enshora_video.broadcast_catalog` 동기화를 정상화한다.
- **배경**: `backend/video/sync/broadcast_catalog.py`는 구현되어 있으나 `infra/jenkins/video/Jenkinsfile`이 API(`enshora-video.service`)만 배포·재시작하고 있어 운영 Kafka에 소비자 그룹이 존재하지 않는다.
- **제외 범위**: Live 상품 동기화 v2 전환(이세훈 담당), 운영 DB 데이터 삭제·카테고리 적재(전희정 담당).

## 2. 변경 내용
- `backend/video/config.py`, `backend/video/.env.example`: `KAFKA_BOOTSTRAP_SERVERS` 기본값을 운영 브로커 기준(`192.168.0.180:9092`)으로 통일한다.
- `infra/jenkins/video/enshora-video-broadcast-sync.service`: `/srv/fastapi-video/current/.venv/bin/python -m video.sync.broadcast_catalog`를 실행하는 systemd 유닛을 추가한다(`Restart=always`, `RestartSec=5`).
- `infra/jenkins/video/Jenkinsfile`:
  - `REQUIRED_ENV_KEYS`에 `KAFKA_BOOTSTRAP_SERVERS`를 추가해 `enshora-video-env` 누락을 배포 전 차단한다.
  - 배포 시 `enshora-video-broadcast-sync.service`를 `/etc/systemd/system/`에 설치 후 `daemon-reload` → `enable` → `restart` → `is-active` 검증을 수행한다.
- `infra/jenkins/README.md`: 영상 백엔드 필수 환경변수(6개)와 방송 동기화 워커 배포·검증 절차를 갱신한다.

## 3. 데이터 호환성 · 롤백 절차
- **호환성**: `apply_broadcast_event`는 `(source_partition, source_offset)` 비교와 소프트 삭제(`is_deleted = 1`)로 멱등 처리하며, `018` 이후 `channel_id` 없이 동작한다.
- **사전 조건**: 배포 전 Jenkins `mlo-02` 폴더의 `enshora-video-env` Secret file에 `KAFKA_BOOTSTRAP_SERVERS=192.168.0.180:9092`를 추가한다.
- **롤백**: 워커 이상 시 대상 서버에서 `systemctl disable --now enshora-video-broadcast-sync.service`로 워커만 즉시 중단하면 API(`enshora-video.service`) 영향 없이 복구된다.

## 4. 검증 계획
- `backend/`에서 `ruff format --check`, `ruff check`, `pytest video/tests -q` 통과
- 배포 후 `fastapi-01`/`02`에서 `systemctl is-active enshora-video-broadcast-sync.service` 및 `kafka-01`에서 `enshora-video-broadcast-catalog-v1` 그룹 `STABLE`·지연 `0` 확인
