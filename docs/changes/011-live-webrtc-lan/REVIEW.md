# 내부망 라이브 송출·시청 연동 — REVIEW

- [PLAN](PLAN.md) · 2026-12-29 · 1차 1단계(Live) 구현 완료, 운영 배포 전

## 1단계 — Live
- 시작 API는 송출 세션을 `idle`로 만들고, 이미 있으면 기존 세션을 이어서 사용한다. 종료한 방송은 409(`BROADCAST_ENDED`)다.
- `POST /api/internal/media/online`은 `127.0.0.1` 요청만 받고 세션을 `publishing`으로 바꾼다. 재연결 알림이 와도 처음 시작 시각을 유지한다.
- 종료 API는 세션과 방송의 종료 시각을 함께 기록하며, 다시 호출해도 값이 바뀌지 않는다.
- `broadcasts.started_at`·`ended_at`이 처음으로 CDC에 실린다. Video는 숫자형 시각을 변환하고 Admin 투영·User 조회본은 두 필드를 쓰지 않는 것을 코드로 확인했다.

## 검증
- `ruff format --check`, `ruff check` — 통과
- `pytest live/tests -q` — 26개 통과, `pytest user/tests -q` — 18개 통과
- 테스트는 SQLite라 MariaDB의 행 잠금(동시 시작)은 확인하지 못했다. 배포 후 동시 요청으로 확인한다.

## 남은 작업
- Live 배포 → MediaMTX → HAProxy → 프론트 순서로 1차를 마친 뒤 2차 송출 제한을 진행한다.
