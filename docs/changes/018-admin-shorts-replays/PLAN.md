# 018 — 관리자 숏클립 · 다시보기 조회 및 미리보기 연동

- **등급**: `R2` (관리자 프론트엔드 화면 추가 및 기존 Video API 연동)
- **담당**: 조경호 · 공유 대상: 이자연(`frontend/` · `backend/admin/`)
- **목표**: `admin.enshora.kro.kr`에서 관리자가 Video 서비스(`GET /api/video/clips`, `GET /api/video/replays`)의 숏클립·다시보기 목록을 조회·검색하고 실제 영상 미리보기를 바로 재생할 수 있게 한다.

## 1. 변경 범위
- **`frontend/src/features/admin/api/console.js`**: `fetchVideoList(kind, { afterId, limit, q }, signal)` 추가 (`GET /api/video/clips`, `GET /api/video/replays` 호출, 커서 페이지네이션 `{ items, next_after_id }` 반환) 및 `console.test.js` 테스트 보완.
- **`frontend/src/features/admin/components/AdminTopbar.vue`**: 상단 메뉴에 `숏클립 관리`(`/shorts`) 항목 추가 (`라이브 방송 관리` · `숏클립 관리` · `다시보기 관리` · `상품 등록`).
- **`frontend/src/router.js`**: 관리자 사이트 라우트에 `/shorts` 추가, `/shorts`와 `/replays`를 새 `AdminVideosPage.vue`에 연결.
- **`frontend/src/pages/AdminVideosPage.vue`** (신규):
  - 숏클립(`/shorts`) · 다시보기(`/replays`) 목록 테이블/카드 조회(썸네일, 제목, 연결 방송, 재생 시간, 조회수, 상태, `route_key`)
  - 검색어 필터 및 `더 보기` 커서 페이지네이션, 로딩·빈 상태·오류 상태 UI
  - `미리보기` 클릭 시 모달에서 실제 `<video controls>`(MinIO `/media/replays/*`, SMB `/media/shorts/*`) 재생
  - `broadcast_route_key`가 있으면 연결 방송 관리(`/broadcasts/:routeKey`) 링크 제공
- **`frontend/src/pages/AdminHomePage.vue`**: `/replays` 분기를 정리해 라이브 방송 관리 전용으로 단순화.

## 2. 검증 계획
- `frontend/`: `npm run test`, `npm run build`
- 배포 후 `egolite`로 `admin01` 로그인 → `https://admin.enshora.kro.kr/shorts` · `/replays` 목록 조회 및 `<video>` 실재생 확인
