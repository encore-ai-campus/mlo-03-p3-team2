# 018 — 관리자 숏클립 · 다시보기 조회 및 미리보기 연동 리뷰

- **브랜치**: `feat/admin-shorts-replays`
- **기준 계획**: [PLAN.md](PLAN.md)

## 1. 변경 요약
- `frontend/src/features/admin/api/console.js` · `console.test.js`: `fetchAdminVideos(kind, { afterId, limit, q }, signal)` 추가 (`GET /api/video/clips`, `GET /api/video/replays`) 및 단위 테스트 3건 추가.
- `frontend/src/features/admin/components/AdminTopbar.vue` · `frontend/src/router.js`: 상단 메뉴에 `숏클립 관리`(`/shorts`) 추가, `/shorts` · `/replays`를 `AdminVideosPage.vue`에 연결.
- `frontend/src/pages/AdminVideosPage.vue`: 숏클립·다시보기 목록 조회, 검색, 커서 페이지네이션(`더 보기`), 연결 방송 관리 링크(`/broadcasts/:routeKey`), `<video controls>` 미리보기 모달 구현.
- `frontend/src/pages/AdminHomePage.vue`: 기존 `/replays` 분기 제거 후 라이브 방송 관리 전용으로 정리.

## 2. 검증 결과
| 영역 | 명령 | 결과 |
| --- | --- | --- |
| 프론트 테스트 | `npm run test` (`frontend/`) | ✅ 45 passed (0 failed) |
| 프론트 빌드 | `npm run build` (`frontend/`) | ✅ 117 modules transformed (320ms) |
| diff 검사 | `git diff --check -- src` | ✅ Clean |

## 3. 남은 작업
- 커밋·PR 병합(`frontend` 라벨) 및 Jenkins 배포 후 `egolite`로 `admin01` 로그인 → `https://admin.enshora.kro.kr/shorts` · `/replays` 목록 조회 및 `<video>` 실재생 확인.
