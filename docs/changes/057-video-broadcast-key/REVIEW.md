# Video 응답 필드 `broadcast_route_key` → `broadcast_key` 변경 — REVIEW

- 관련 PLAN: [PLAN.md](PLAN.md) | 이슈: #328 | PR: #330(1단계 프론트 양방향 호환), #332(2단계 Video API·문서), 3단계 프론트 정리 PR

## 1. 검증 결과
- **1단계 (`frontend/`, PR #330)**: `npm.cmd run test` 122/122 통과, `npm.cmd run build` 성공. `main` 머지 후 `jenkins/merge/330/frontend` 배포(`blue → green`) 및 실서빙 번들(`index-B4wtqBG4.js`, `AdminVideosPage-BCOBhgo9.js`) 양방향 읽기 확인.
- **2단계 (`backend/video/`, PR #332)**: `video/.venv` 기준 `ruff format --check user admin video live`(111 files formatted), `ruff check user admin video live`(통과), `pytest video/tests -q`(50 passed). `user`·`admin`·`live` 단위 테스트는 로컬 서비스별 `.venv` 미구성 및 무관 영역으로 미실행. `main` 머지 후 `jenkins/merge/332/video` 배포(`green → blue`) 및 실운영 `/api/video/clips`, `/api/video/replays` 응답의 `broadcast_key` 반환(`broadcast_route_key` 미포함) 확인.
- **3단계 (`frontend/`, 정리 PR)**: `npm.cmd run test` 124/124 통과, `npm.cmd run build` 성공(475ms). 활성 코드 전역 검색 결과 `broadcast_route_key` 참조 0건(백엔드 회귀 방지 단언 `test_video_api.py:193` 제외).
- **AC 충족 여부**:
  - AC-01(완료): 숏클립·다시보기 목록·상세 및 생성 응답에 `broadcast_key` 반환, `broadcast_route_key` 제거 확인.
  - AC-02(완료): 연결 방송 없음·삭제·미존재 3종 케이스 모두 `null` 반환 단위 테스트 통과.
  - AC-03(완료): 1단계 선배포 → 2단계 Video 배포 → 3단계 정리 순서로 전환해 좋아요·"방송 관리" 링크 중단 방지.
  - AC-04(완료): Video(`ruff`·`pytest`) 및 프론트(`test`·`build`) 전체 통과.

## 2. 리뷰 · 보완 내역
- `main`에 선행 반영된 `docs/12-data-standard-terms.md`(데이터 표준 용어)에서도 Video 응답을 `broadcast_key` 사용 상태로 함께 갱신했다.
- `test_video_api.py`의 `test_create`를 `clip`·`replay` 양쪽과 목록·상세·생성 4경로로 확장하고 `"broadcast_route_key" not in result` 회귀 검증을 추가했다.
- `broadcastCatalog.js` 내부 정규화 속성 `broadcastRouteKey`와 기존 `broadcast_id` 폴백은 범위 밖이므로 유지했다.

## 3. 남은 과제 · 공유 사항
- **공유**: 프론트엔드(`@naturedevworks`)·라이브(`@hun117`) 담당자에게 3단계 전환 완료 공유.
- **운영 참고**: 프론트 3단계 배포 직전까지 열려 있던 기존 브라우저 탭은 새로고침 시 최신 번들로 전환된다. 롤백이 필요하면 프론트를 1단계 양방향 호환 버전(#330)으로 먼저 복구한 뒤 Video를 되돌린다.
