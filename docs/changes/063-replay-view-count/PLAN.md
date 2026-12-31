# 다시보기 재생수 집계 추가 — PLAN

- 위험도: R2 | 담당: 조경호 | 상태: 구현·검증 완료 ([REVIEW](REVIEW.md)) | 이슈: #348 | 공유: 프론트엔드(이자연), 라이브(이세훈)

## 1. 목적과 범위
- 목적: 다시보기 영상이 실제로 재생될 때 `video_assets.view_count`를 증가시켜, 신규 자동 녹화 다시보기의 조회수가 `0회`로 고정되는 문제(#348)를 해결한다.
- 제외 범위: 숏클립(`clip`) 재생수 집계(자동 전환·프리뷰 기준 별도 확정 후 후속 진행), DB 스키마 변경, 시청 기록 테이블·중복 방지(브라우저/시간 제한), 관리자 통계 파이프라인 연동.

## 2. 변경 계약 · 인수 조건 (AC)
- Video API: `POST /api/video/replays/{route_key}/views` 추가(비로그인 허용). `asset_type = 'replay'`이고 `status = 'published'`인 행만 원자적으로 `view_count = view_count + 1` 증가 후 `200 OK`로 `{"view_count": <int>}`를 반환한다. 미존재·비공개·숏클립 키는 `404 NOT_FOUND`를 반환한다. `repository.increment_view_count(conn, kind, route_key)`는 추후 숏클립 엔드포인트에서 재사용할 수 있게 `kind`를 받는다.
- 프론트엔드: `videoAssets.js`에 `recordReplayView(routeKey)`를 추가한다(실패 시 예외 없이 `null` 반환). `useReplayVideo.js`에서 `item.type === 'replay'`일 때 첫 `playing` 이벤트에 1회만 호출하고(버퍼링·탐색·재개 시 재호출 방지, 숏클립·홈 프리뷰 제외), 응답의 `view_count`가 숫자면 `item.views`에 즉시 반영한다.
- 문서: `SPEC.md`의 Video API 설명에 다시보기 재생수 증가 엔드포인트를 반영한다.
- AC-01: `POST /api/video/replays/{route_key}/views` 호출 시 공개된 다시보기의 `view_count`가 1 증가하고 갱신된 `view_count`를 반환한다.
- AC-02: 미존재·비공개·`clip` 타입 `route_key`로 호출하면 `404 NOT_FOUND`를 반환하고 기존 값을 변경하지 않는다.
- AC-03: 프론트엔드에서 다시보기를 재생하면 첫 `playing` 시 1회만 호출되어 `조회 N`에 즉시 반영되며, 버퍼링·재개 시 중복 호출되지 않고 숏클립 재생에서는 호출되지 않는다.
- AC-04: Video(`ruff`, `pytest`)와 프론트엔드(`npm run test`, `npm run build`) 검증이 통과한다.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일:
  - 백엔드: `backend/video/asset/router.py`, `backend/video/asset/repository.py`, `backend/video/asset/schemas.py`, `backend/video/tests/test_video_api.py`
  - 프론트엔드: `frontend/src/features/live/api/videoAssets.js`, `frontend/src/features/live/hooks/useReplayVideo.js`, `frontend/src/features/live/hooks/useReplayVideo.test.js`
  - 문서: `docs/changes/063-replay-view-count/PLAN.md`, `docs/changes/063-replay-view-count/REVIEW.md`, `PLAN.md`, `SPEC.md`
- 검증 명령:
  - 백엔드(`backend/`): `python -m ruff format --check video`, `python -m ruff check video`, `python -m pytest video/tests -q`
  - 프론트엔드(`frontend/`): `npm run test`, `npm run build`
- 위험 / 복구: 기존 `video_assets.view_count` 컬럼만 사용하므로 DB 마이그레이션 부담이 없다. 프론트엔드는 조회수 API 실패를 무시하므로 `video`·`frontend` 배포 시차가 생겨도 재생에 영향이 없으며, 문제 시 해당 커밋을 되돌려 복구한다.
