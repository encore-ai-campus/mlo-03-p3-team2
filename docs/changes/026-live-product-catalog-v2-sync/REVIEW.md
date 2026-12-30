# 026 — Live 상품 동기화 v2 재개 검증

- 관련 계획: [PLAN.md](PLAN.md)
- 관련 이슈: [#230 7번](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/230)
- 검증 시각: 2026-12-29 12:33 UTC

## 설정 및 적용
- 로컬 `backend/live/.env`의 두 Kafka 키를 v2로 설정하고 Live `Settings`가 읽는 값을 확인했다.
- Jenkins `mlo-02`의 `enshora-live-env`에 두 키를 반영했다. Jenkins에서 다시 읽은 파일의 지문이 변경 예정 파일과 일치했다.
- 운영 Live 현재 릴리스에 설정을 반영하고 `enshora-live-product-sync.service`만 재시작했다.

## Kafka와 Live DB 검증

| 파티션 | 전환 전 커밋 위치 | 전환 후 커밋 위치 | 브로커 끝 위치 | Lag | Live DB 마지막 저장 위치 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 2177 | 4329 | 4329 | 0 | 4328 |
| 1 | 2259 | 4503 | 4503 | 0 | 4502 |

- 기존 v2 그룹의 커밋 위치에서 재개했다. Lag 합계는 4,396에서 0으로 줄었다.
- 운영 v2 그룹은 `STABLE`이고 멤버는 `192.168.0.173` 한 대다. v1 그룹은 `EMPTY`다.
- 공개 Live 헬스와 방송 목록은 각각 HTTP 200을 반환했다. 상품 워커 재시작 전후 Live API PID는 동일했다.
- 운영 전환 때는 코드 변경 없이 실제 설정, 브로커, Live DB 읽기 전용 조회, 공개 API를 검증했다.

## 코드 기본값 정리 (2026-12-30)
- `backend/live/config.py`와 `.env.example`의 토픽·그룹 기본값을 v2로 바꾸고 `SPEC.md`·`docs/kafka/`를 맞췄다. `.env` 없이 읽은 기본값이 v2인 것을 확인했다.
- 백엔드 Ruff 검사와 User 테스트 24개를 통과했다. Live 테스트는 로컬에 `minio` 패키지가 없어 `test_recording.py`를 빼고 실행했다.
