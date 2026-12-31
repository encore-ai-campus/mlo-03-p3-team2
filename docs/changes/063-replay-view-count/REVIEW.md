# 다시보기 재생수 집계 추가 — REVIEW

- 관련 PLAN: [PLAN.md](PLAN.md) | 이슈: #348

## 1. 검증 결과
- 백엔드(`backend/`): `ruff format --check video` 통과, `ruff check video` 통과, `pytest video/tests -q` 56건 통과(신규 6개 케이스 포함).
- 프론트엔드(`frontend/`): `npm run test` 129건 통과(신규 3개 케이스 포함), `npm run build` 성공.
- AC 충족 여부: AC-01(완료), AC-02(완료), AC-03(완료), AC-04(완료).

## 2. 리뷰 · 보완 내역
- `backend/video/asset/repository.py`의 `increment_view_count(conn, kind, route_key)`는 `kind`와 `status = 'published'` 조건으로 원자적 `view_count + 1` 후 갱신 값을 반환하도록 단순화해 추후 숏클립 엔드포인트에서 바로 재사용할 수 있게 했다.
- `frontend/src/features/live/hooks/useReplayVideo.js`는 `useLiveStream.js`의 `handlePlaying` 패턴에 맞춰 `item.type === 'replay'` 첫 재생 시 1회만 호출하고 응답 숫자를 `item.views`에 즉시 반영하도록 구성했다.

## 3. 남은 과제 · 공유 사항
- `video`·`frontend` 운영 배포 후 신규 다시보기 재생 시 `조회 0` → `조회 1` 반영 확인 필요.
- 숏클립 재생수 집계(`POST /api/video/clips/{route_key}/views`)는 자동 전환·최소 시청 시간 기준을 확정한 뒤 별도 이슈로 진행.
- 프론트엔드(`videoAssets.js`·`useReplayVideo.js`) 변경 사항을 이자연님과 공유하고, 이슈 #348에 이세훈님께 결과 공유.
