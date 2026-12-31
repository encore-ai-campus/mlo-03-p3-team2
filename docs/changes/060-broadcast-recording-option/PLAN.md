# 녹화하지 않는 방송 — PLAN

- 위험도: R3 (DB 스키마, MediaMTX 설정) | 담당: 이세훈 | 상태: [운영 배포 · 녹화 안 하는 방송 확인 완료](REVIEW.md) | 공유: 조경호(공용 DB), 이자연(관리자 화면)

## 1. 목적과 범위
- **목적**: 녹화 부담 없이 방송을 계속 켜 둘 수 있게, 방송을 만들 때 녹화 여부를 고른다.
- **현재**: 모든 방송을 녹화하고 종료 후에만 지운다. 1시간에 약 1.1GB가 쌓여 상시 방송은 약 10시간 뒤 디스크가 찬다(여유 11GB, 2026-12-29 기준).
- **제외 범위**: 만든 뒤 녹화 여부 변경, 상시 방송 자동 송출, 시청자 화면 변경.

## 2. 변경 계약 · 인수 조건 (AC)
- **DB**: `broadcasts.is_recording_enabled BOOLEAN NOT NULL DEFAULT TRUE` 추가. 기존 방송은 그대로 녹화한다.
- **Live API**: `POST /api/live/broadcasts`에 선택 항목 `is_recording_enabled`(기본 `true`)를 받고, 방송 조회 응답에 같은 값을 넣는다.
- **관리자 화면**: 새 방송 창에 "녹화하고 다시보기로 저장" 체크박스(기본 켜짐), 방송 상세에 "녹화 안 함" 표시.
- **MediaMTX**: API를 `127.0.0.1:9997`로 켠다. 녹화·알림 설정은 `pathDefaults`로 옮기고, 알림의 `$G1`은 `$MTX_PATH`로 바꾼다. API로 추가한 경로에는 `$G1`이 없기 때문이다.
- **녹화 끄기**: 녹화하지 않는 방송이면 Live가 `POST /v3/config/paths/replace/media/{route_key}`에 `{"record": false}`를 보낸다.
  - 송출 세션 시작 때(영상이 들어오기 전): 실패하면 503을 반환하고 송출을 시작하지 않는다.
  - `online` 알림 때: MediaMTX 재시작으로 사라진 설정을 다시 넣는다. 방송 시작 시각을 먼저 커밋하고, 실패하면 503을 반환해 기존 `curl` 재시도(2초 간격, 15번)를 쓴다.
  - 종료 후에도 경로 설정은 지우지 않는다. 지우면 남은 송출이 다시 녹화될 수 있고, MediaMTX를 재시작하면 사라진다.
- **업로더**: 녹화하지 않는 방송이 끝나면 합치기·업로드 없이 남은 파일만 지운다(재시작 직후 생긴 짧은 파일).
- **AC-01**: 녹화하지 않는 방송은 송출 중 녹화 파일이 생기지 않고, 종료해도 다시보기가 등록되지 않는다.
- **AC-02**: 일반 방송은 지금처럼 녹화되고 다시보기로 등록된다.
- **AC-03**: 송출 중 MediaMTX를 재시작하면 자동 재연결 뒤 녹화가 다시 꺼지고, 그때 송출이 추가로 끊기지 않는다.
- **AC-04**: MediaMTX API가 실패해도 방송 시작 시각은 저장되고, API가 복구되면 재시도로 녹화가 꺼진다.

## 3. 수정 파일 · 검증 · 복구
- **수정 파일**: `backend/live/`(`broadcast/`, `studio/`, `media/`, `recording/uploader.py`, `config.py`, `.env.example`, `sql/001_schema.sql`, 새 `sql/006_broadcast_recording.sql`, `tests/`), `infra/mediamtx/mediamtx.yml`, `frontend/src/pages/AdminHomePage.vue`·`AdminBroadcastPage.vue`. 완료 후 `SPEC.md`·루트 `PLAN.md`는 바꿀 내용을 먼저 보고한다.
- **검증**: AGENTS.md 5장의 백엔드·프론트엔드 명령. AC-01~04는 로컬 MediaMTX v1.23.0에 실제로 송출해 확인한다. 방송 CDC를 읽는 Admin·User·Video·Spark가 새 컬럼을 무시하는지도 확인한다.
- **배포 순서**: ① 운영 DB 컬럼 → ② Live → ③ MediaMTX → ④ 프론트. Live는 `$G1`과 `$MTX_PATH` 알림을 모두 받는다. ①과 ③은 실행 전에 작업자 승인을 받고, ③은 송출이 끊기므로 방송이 없을 때 한다.
- **데이터 호환성**: 기본값이 있는 컬럼 추가라 이전 Live도 그대로 동작한다.
- **롤백**: 프론트 → MediaMTX(백업한 설정) → Live 순으로 되돌린다. 컬럼은 남겨 둔다. 되돌리면 상시 방송도 다시 녹화되므로 먼저 종료한다.
- **주의**: 송출 중에 `mediamtx.yml`을 고치면 자동으로 다시 읽으면서 API 설정이 사라지고, 연결이 유지되면 `online` 알림도 오지 않아 녹화가 다시 켜질 수 있다. 설정은 방송이 없을 때만 고친다.
