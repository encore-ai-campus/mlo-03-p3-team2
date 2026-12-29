# 라이브·숏클립·다시보기 화면 주소 분리 — PLAN

- 위험도: R2 | 담당: 이세훈 | 상태: 구현 완료 · 배포 전 | 공유: 이자연(스토어·관리자 화면)

## 1. 목적과 범위
- 목적: 지금은 세 종류가 모두 `/live/:id`를 쓴다. 주소만 보고 영상 종류를 알 수 있게 나눈다.
- 제외 범위: 백엔드 API·DB·HAProxy·Nginx, 시청 중 종료된 방송의 다시보기 안내, Nginx `/media/clips/` 누락.
- `ProductDetailPage.vue`는 [이슈 230](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/230)과 겹치므로 수정하지 않는다. "방송 보기" 링크는 `/live/:id`로 두고 주소 교정으로 처리한다.

## 2. 변경 계약 · 인수 조건 (AC)
- API / DB: 없음
- 화면 주소: `:id`는 기존 `route_key`를 그대로 쓰고, 세 주소 모두 `LivePage`를 사용한다.

| 종류 | `type` | 주소 |
| --- | --- | --- |
| 라이브 | `live` | `/live/:id` |
| 숏클립 | `clip` | `/shorts/:id` |
| 다시보기 | `replay` | `/replays/:id` |

- 주소 생성: `broadcastPath(type, routeId)` 하나로 통일한다.
- 주소 교정: 영상을 불러온 뒤 주소와 종류가 다르면 `router.replace`로 바꾼다. 종류는 `resolveBroadcastByRoute()` 결과의 `type`으로 판단한다(Live API의 `broadcast_type`은 종료 후에도 `live`).
- 화면 제목: 라우터가 이동할 때 제목을 기본값으로 되돌리므로 주소 교정이 끝난 뒤 영상 제목을 넣는다.
- AC-01: 홈·검색에서 영상을 열거나 이전·다음으로 넘기면 종류에 맞는 주소가 된다.
- AC-02: 기존 `/live/:id` 숏클립·다시보기 링크가 새 주소로 바뀌고, 영상 제목이 유지되며, 뒤로 가기로 되돌아오지 않는다.
- AC-03: 종료된 라이브는 다시보기가 있으면 `/replays/:id`로 바뀌고, 없으면 `/live/:id`에서 "방송 종료"를 표시한다.
- AC-04: 공유 링크와 관리자 "스토어에서 보기"가 새 주소를 쓴다.
- AC-05: 세 주소 모두 새로고침과 닫기(이전 화면, 없으면 홈의 해당 구역)가 동작한다.

## 3. 수정 파일 · 검증 · 복구
- 추가: `frontend/src/features/live/data/broadcastPath.js`(+테스트)
- 수정: `frontend/src/router.js`, `pages/{LivePage,SearchPage,AdminVideosPage}.vue`, `features/live/components/{BroadcastCard,HeroCarousel,BroadcastPlayer}.vue`
- 문서: 완료 후 `REVIEW.md`. 루트 `PLAN.md` 색인은 바꿀 내용을 먼저 보고한다.
- 검증: `frontend/`에서 `npm run test`, `npm run build` + 브라우저에서 AC-01~05 확인
- 순서: 이슈 230의 데이터 삭제(4번) 전에 배포해 기존 라이브·다시보기로 확인한다.
- 복구: 프론트엔드를 이전 버전으로 되돌린다. 그동안 공유된 `/shorts/:id`·`/replays/:id` 링크는 홈으로 이동한다.
