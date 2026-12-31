# Video 응답 필드 `broadcast_route_key` → `broadcast_key` 변경 — PLAN

- 위험도: R2 | 담당: 조경호 | 상태: 완료 ([REVIEW](REVIEW.md)) | 이슈: #328 | 공유: 프론트엔드(이자연), 라이브(이세훈)

## 1. 목적과 범위
- 목적: 상품 API·관리자 집계와 동일하게 Video API의 연결 방송 키 응답 필드명을 `broadcast_route_key`에서 `broadcast_key`로 통일한다.
- 이름 규칙: `route_key`는 자기 자신의 주소 키, `broadcast_key`는 연결된 방송(`broadcasts`, 라이브·다시보기·클립 공통)의 `route_key`.
- 제외 범위: DB 테이블·컬럼(`video_assets.route_key`, `broadcast_catalog.route_key`), 컬럼 길이, API·화면 URL, 프론트 내부 정규화 속성(`broadcastRouteKey`), `broadcast_id` 폴백 재설계, 과거 `docs/changes/` 이력 문서.

## 2. 변경 계약 · 인수 조건 (AC)
- Video API(6개 엔드포인트 공통): 응답 `Asset`의 `broadcast_route_key`를 `broadcast_key`(`str | None = None`)로 변경한다. 연결 방송이 없거나 삭제·미존재이면 `null`을 반환한다.
- 프론트엔드: 1단계에서 `broadcast_key || broadcast_route_key` 순으로 양방향 수용하고, Video 배포 확인 후 3단계에서 `broadcast_route_key`를 제거한다.
- 문서: `SPEC.md`에 `route_key`와 `broadcast_key` 이름 규칙을 추가한다.
- AC-01: 숏클립·다시보기 목록 및 상세(`/api/video/clips*`, `/replays*`, `/assets*`) 응답에 `broadcast_key`가 반환되고 `broadcast_route_key`는 제거된다.
- AC-02: 연결된 방송이 없거나 삭제·미존재이면 `broadcast_key`는 `null`이다.
- AC-03: 숏클립·다시보기 좋아요와 관리자 영상 목록의 "방송 관리" 링크가 단계 전환 중 끊김 없이 동작한다.
- AC-04: Video(`ruff`, `pytest`)와 프론트엔드(`npm run test`, `npm run build`) 검증이 통과한다.

## 3. 단계별 PR · 수정 파일 · 검증 · 복구
- **1단계 PR (`frontend` 배포)**: 프론트 양방향 호환 적용 및 회귀 테스트 추가, `docs/changes/057-video-broadcast-key/PLAN.md`·`PLAN.md` 등록.
  - 수정: `frontend/src/features/live/data/broadcastCatalog.js`, `frontend/src/pages/AdminVideosPage.vue`, `frontend/src/features/live/data/broadcastCatalog.test.js`
- **2단계 PR (`video` 배포, 1단계 운영 배포 확인 후)**: Video SQL·스키마·테스트 변경 및 `SPEC.md` 갱신.
  - 수정: `backend/video/asset/repository.py`, `backend/video/asset/schemas.py`, `backend/video/tests/test_video_api.py`, `SPEC.md`
- **3단계 PR (`frontend` 배포, 2단계 운영 배포 및 실응답 확인 후)**: 프론트 `broadcast_route_key` 제거, 테스트 정리, `REVIEW.md` 작성.
  - 수정: `frontend/src/features/live/data/broadcastCatalog.js`, `frontend/src/pages/AdminVideosPage.vue`, `frontend/src/features/live/data/broadcastCatalog.test.js`, `docs/changes/057-video-broadcast-key/REVIEW.md`, `PLAN.md`
- 검증 명령:
  - 프론트(`frontend/`): `npm.cmd run test`, `npm.cmd run build`
  - 백엔드(`backend/`): `ruff format --check`, `ruff check`, `pytest` (`video/tests` 포함)
- 위험 / 복구: `frontend/`와 `backend/video/`는 Jenkins 배포가 독립 실행되므로 반드시 PR을 분리하고 각 단계의 머지 태그(`jenkins/merge/<PR>/frontend|video`)·운영 반영을 확인한 뒤 다음 단계로 진행한다. 3단계 이후 롤백 시 프론트를 1단계 양방향 호환 버전으로 먼저 복구한 뒤 Video를 되돌린다.
