# 관리자 방송 통계 화면 연결 — PLAN

- 위험도: R2 | 담당: 이자연 | 상태: [구현·로컬 검증 완료 · 배포 전](REVIEW.md) (작업자 요청으로 범위 변경, 2026-12-30) | 공유: 이세훈(방송 목록 API 사용)

## 1. 목적과 범위
- 목적: 대시보드 `방송별 통계`에서 한 줄을 누르면 라이브 방송 관리의 `방송 통계` 탭이 열리고, 그 방송의 같은 데이터를 화면으로 보여준다.
- 진행 중인 방송은 30분 배치 값이 아직 비어 있을 수 있으므로 같은 탭에 실시간 값을 함께 보여준다.
- 변경 이력: 처음에는 관리자 홈에 `진행 중인 방송` 표를 두려 했으나 요청과 달라 제거한다. 실시간 조회 API는 `방송 통계` 탭에서 쓴다.
- 제외 범위: 누적 시청 수, 상품 조회 수, 전환율, 분 단위 추이, 오늘 매출
- DB·Kafka·워커·환경변수 변경: 없음

## 2. 변경 계약
- **이동**: 표의 줄 전체가 `/broadcasts/{route_key}?panel=stats&start_date=…&end_date=…` 링크다. 표에 적용된 조회 기간을 그대로 넘긴다. 관리자 홈의 `통계` 버튼도 `?panel=stats`로 연결한다.
- **집계 통계**: 기존 `GET /api/admin/analytics/results`를 `broadcast_key`로 조회한다. 항목·이름·계산·표시 형식은 표와 같은 코드를 쓴다. 일별 결제금액 차트도 함께 보여준다.
- **기간**: 주소에 기간이 없으면 방송 시작일부터 오늘까지(KST)로 한다.
- **실시간 통계**: 송출 중일 때만 `GET /api/admin/broadcasts/realtime`(신규, 관리자 로그인 필수)에서 해당 방송 값을 5초마다 가져온다. 현재 시청자 수는 `GET /api/live/broadcasts`의 `viewer_count`를 10초마다 가져온다.

| 실시간 API 필드 | 기준 (모두 방송 시작부터 지금까지) |
| --- | --- |
| `id`, `route_key`, `title`, `started_at` | Admin 방송 목록 중 시작했고 종료되지 않은 라이브(상시 반복 포함) |
| `chat_count` | 삭제되지 않은 채팅 수 |
| `like_count` | 좋아요를 누른 계정 수(집계 통계와 같은 기준) |
| `paid_order_count`, `sold_quantity`, `sales_amount` | 현재 `paid`인 주문. 환불 제외, 테스트 결제 포함. 금액은 Gold와 같은 10원 단위 반올림 |

- 방송 목록이나 주문 v2 초기 적재가 끝나지 않았으면 실시간 API는 503을 반환한다.

## 3. 인수 조건
- [x] AC-01: 표의 한 줄을 누르면 해당 방송의 `방송 통계` 탭이 바로 열리고, 모든 항목 값이 누른 줄과 같다.
- [x] AC-02: 관리자 홈의 `통계` 버튼과 상세 화면의 탭으로도 같은 화면이 열린다.
- [x] AC-03: 송출 중인 방송은 실시간 값이 자동으로 바뀌고, 종료·송출 전 방송에는 실시간 영역이 없다.
- [x] AC-04: 값이 없으면 `수집 전`으로 나온다. 로딩·빈 상태·오류를 구분하고, 실시간과 집계 중 한쪽이 실패해도 다른 쪽은 보인다.
- [x] AC-05: 실시간 API는 삭제·취소·환불·중복 이벤트를 바르게 반영하고, 비로그인은 401이다.
- [x] AC-06: 키보드로도 이동할 수 있고, 모바일에서 페이지가 가로로 넘치지 않는다.

## 4. 수정 파일 · 검증 · 복구
- 백엔드: `backend/admin/realtime/`(`lists.py`·`repository.py`), `backend/admin/dashboard/`(`router.py`·`repository.py`), `backend/admin/tests/test_admin_api.py`
- 프론트: `frontend/src/features/admin/`의 `api/dashboard.js`, `data/analyticsMetrics.js`, `components/`(`AnalyticsBroadcastTable.vue`·`AdminAnalyticsPanel.vue`, 신규 `AdminBroadcastStats.vue`·`AdminLiveStats.vue`·`analytics.css`), `frontend/src/pages/`(`AdminBroadcastPage.vue`·`AdminHomePage.vue`·`AdminAnalyticsPage.vue`)
- 검증: AGENTS.md 5장의 백엔드·프론트 명령, 로컬 브라우저 확인
- 배포: `admin` → `frontend`. 복구는 프론트 → Admin 순서로 되돌린다. 저장 데이터는 바뀌지 않는다.
