# Video 방송 조회본 동기화 워커 등록 · 배포 반영 — REVIEW

- 기준 계획: [PLAN.md](PLAN.md)
- 브랜치: `feat/video-broadcast-sync-worker`

## 1. 구현 요약
- `backend/video/config.py`, `backend/video/.env.example`: `KAFKA_BOOTSTRAP_SERVERS` 기본값을 `192.168.0.180:9092`로 변경했다.
- `infra/jenkins/video/enshora-video-broadcast-sync.service`: `video.sync.broadcast_catalog`를 `/srv/fastapi-video/current`에서 실행하는 상시 systemd 유닛을 추가했다.
- `infra/jenkins/video/Jenkinsfile`: `REQUIRED_ENV_KEYS`에 `KAFKA_BOOTSTRAP_SERVERS`를 추가하고, 배포 시 `enshora-video-broadcast-sync.service` 설치·`daemon-reload`·`enable`·`restart`·`is-active` 검증을 수행하도록 반영했다.
- `infra/jenkins/README.md`: 영상 백엔드 필수 환경변수(6개)와 방송 동기화 워커 배포 검증 절차를 갱신했다.

## 2. 검증 결과
| 영역 | 명령 | 결과 |
| --- | --- | --- |
| 백엔드 포맷 | `python -m ruff format --check user admin video live` | ✅ 통과 (`109 files already formatted`) |
| 백엔드 린트 | `python -m ruff check user admin video live` | ✅ 통과 (`All checks passed!`) |
| Video 테스트 | `python -m pytest video/tests -q` | ✅ 통과 (`46 passed`) |
| User 테스트 | `python -m pytest user/tests -q` | ✅ 통과 (`24 passed`) |

## 3. 운영 반영 상태 · 남은 작업
1. ✅ Jenkins `mlo-02` 폴더의 Secret file `enshora-video-env`에 `KAFKA_BOOTSTRAP_SERVERS=192.168.0.180:9092` 및 운영 CORS 포함 `.env` 업데이트 완료.
2. PR 병합 시 `video` 라벨을 붙여 배포하고, `fastapi-01`/`02`에서 `systemctl is-active enshora-video-broadcast-sync.service`와 `kafka-01`에서 `enshora-video-broadcast-catalog-v1` 그룹 `STABLE`·지연 `0`을 확인한다.
3. 이슈 #230의 4~5번(DB 정리·숏클립 분류) 이후 7번 단계에서 지운 방송이 되살아나지 않는지 최종 확인한다.
