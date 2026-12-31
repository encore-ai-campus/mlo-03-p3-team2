# 녹화하지 않는 방송 — REVIEW

- 상태: 구현·로컬 검증 완료 · 배포 전 | [PLAN](PLAN.md)

## 1. 구현 결과
- `backend/live/media/recording.py`: MediaMTX API로 방송 하나의 녹화를 끈다. 송출 세션 시작과 `online` 알림에서 호출한다.
- `online` 알림은 방송 시작 시각을 먼저 커밋한 뒤 녹화를 끈다. 실패하면 503을 반환해 기존 `curl` 재시도를 쓴다.
- 영상이 들어온 뒤의 세션 조회에서는 녹화를 끄지 않는다. 관리자 화면이 송출 종료 때도 같은 API를 써서, MediaMTX가 응답하지 않으면 종료하지 못하기 때문이다.
- `is_recording_enabled`는 방송 상세 응답에만 넣었다. 목록에서는 쓰지 않는다.
- `mediamtx.yml`의 공통 설정을 `pathDefaults`로 옮겨, Live는 `{"record": false}`만 보낸다.

## 2. 검증 (2026-12-31, 로컬)
- `ruff format --check`·`ruff check` 통과. pytest user 31, admin 52, video 50, live 54개 통과(SQLite). `npm run test` 126개, `npm run build` 통과.
- 저장소의 `mediamtx.yml`(녹화 경로만 변경)로 MediaMTX v1.23.0을 띄우고 ffmpeg로 WHIP 송출했다. 11개 항목 모두 통과.

| 인수 조건 | 결과 |
| --- | --- |
| AC-01 녹화 안 함 | 송출 중 파일 0개, 종료 후 다시보기 등록 없음 |
| AC-02 일반 방송 | 녹화 계속, 재시작으로 나뉜 두 조각이 다시보기 하나로 등록됨(저장소·Video API는 가짜) |
| AC-03 재시작 | 재연결 뒤 녹화가 다시 꺼짐. 약 21KB 파일 하나만 남고 송출은 추가로 끊기지 않음 |
| AC-04 API 실패 | 시작 시각은 저장되고, 복구 뒤 `curl` 재시도로 녹화가 꺼짐 |

- 관리자 화면: 체크박스를 끄고 만든 방송에 `false`가 저장되고 "녹화 안 함"이 표시됨. 일반 방송에는 표시되지 않음.
- CDC 소비자(코드 확인): Admin·User·Video·Spark Silver는 필요한 필드만 골라 읽어 새 컬럼의 영향이 없다.

## 3. 남은 일
- 운영 적용: DB 컬럼(`006_broadcast_recording.sql`) → Live → MediaMTX → 프론트. DB와 MediaMTX는 작업자 승인 후 진행한다.
- 확인하지 못한 것: MariaDB에서 `006` 실행, Linux 서버의 `runOnOnline`, 실제 브라우저 카메라 송출, 며칠 이상 연속 송출.
- MediaMTX 적용 전에 운영 서버의 설정이 저장소와 같은지 확인한다.
