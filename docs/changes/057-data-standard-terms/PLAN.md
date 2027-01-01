# 데이터 표준 용어 정리와 지표 통일 — PLAN

- 위험도: R2 | 담당: 이자연 | 상태: [구현·로컬 검증 완료](REVIEW.md)(작업자 요청, 2026-12-31) | 공유: 이세훈(최대 동시 시청자 기록), 전희정·조경호(DB 후속 항목)

## 1. 목적과 범위
- 목적: META# 등록 전에 같은 이름은 같은 뜻으로, 같은 뜻은 같은 이름으로 맞춘다. 기준은 [12-data-standard-terms.md](../../data-standard/12-data-standard-terms.md)에 둔다.
- 방송 키 규칙(2026-12-31 확정): 자기 자신의 주소 키는 `route_key`, 다른 데이터에서 방송을 가리키면 `broadcast_key`. 이 작업은 규칙만 문서화한다.
- 담당자 처리: Video 응답 `broadcast_route_key` → `broadcast_key`(Video API, 프론트, 테스트, `SPEC.md`). 이 작업에서 고치지 않는다.
- 제외 범위: DB 컬럼 이름·길이 변경(R3, 별도 승인), 누적 시청 수·상품 조회수 집계(PR #309에서 진행 중), 전환율 표시(#309 이후), 감성 분석(보류)

## 2. 변경 계약 · 인수 조건 (AC)
- API: 필드 이름은 그대로 두고 실시간 `paid_order_count`의 뜻만 일별 집계와 맞춘다. 환불된 주문도 결제된 주문으로 센다. 대상은 `/api/admin/dashboard`, `/api/admin/broadcasts/realtime`이다.
- API: `paid_order_amount`, `sales_amount`, `sold_quantity`는 지금처럼 환불을 뺀다.
- Live: 송출 중 시청자 수를 보낼 때 `studio_sessions.peak_viewer_connections`보다 크면 갱신한다. 대기(읽기 전용) 서버는 기록하지 않는다.
- 화면: 관리자 지표 이름을 표준 용어로 통일하고, 환불 포함 여부를 함께 적는다.
- DB·Kafka·환경변수: 없음
- AC-01: 결제 후 환불하면 결제 주문 수는 그대로이고 결제금액은 줄어든다. 결제 전 취소는 세지 않는다.
- AC-02: 송출 중 동시 시청자가 늘면 최댓값이 저장되고, 줄어도 낮아지지 않는다. 송출 전에는 기록하지 않는다.
- AC-03: 같은 지표는 대시보드·실시간·집계 화면에서 같은 이름으로 나온다.

## 3. 수정 파일 · 검증 · 복구
- 백엔드: `backend/admin/realtime/repository.py`, `backend/live/chat/router.py`, `backend/live/studio/repository.py`와 각 테스트
- 프론트: `frontend/src/features/admin/`의 `AdminDashboard.vue`·`AdminLiveStats.vue`·`AnalyticsKpiGrid.vue`·`analyticsMetrics.js`·`pipelineOverview.js`, `frontend/src/pages/AdminBroadcastPage.vue`
- 문서: `docs/12-data-standard-terms.md`, `docs/01`, `docs/README.md`, `docs/kafka/admin.md`, `SPEC.md`
- 검증: AGENTS.md 5장의 백엔드·프론트 명령
- 복구: 커밋을 되돌린다. 저장된 데이터 변환이 없고, 기록된 최대 동시 시청자 수는 남아도 문제가 없다.
