# 065-admin-security-tab 리뷰 (프론트엔드 1차 구현)

- **브랜치**: `feat/admin-security-tab`
- **관련 이슈**: #364
- **완료 범위**: 프론트엔드 관리자 `보안`(`/security`) 탭 및 단위 테스트
- **미구현(후속 담당 연동)**: `backend/admin/sql/010_admin_security.sql`, `pipeline/gold/security_gold.py` JDBC 싱크, `backend/admin/security/` API (`GET /api/admin/security/overview`)

## 1. 구현 요약
- `frontend/src/router.js`: `/security` 라우트(`requiresAdmin: true`, `title: '보안 관제 | Enshora'`) 추가
- `frontend/src/features/admin/components/AdminTopbar.vue`: 7번째 `보안` 탭 추가
- `frontend/src/features/admin/api/security.js`: `fetchAdminSecurityOverview({ startDate, endDate })` 추가(API 오류 시 데모 목업으로 덮지 않고 상태 코드 포함 에러 전파)
- `frontend/src/pages/AdminSecurityPage.vue` · `AdminSecurityPanel.vue` · `SecurityHourlyChart.vue` · `security.css`:
  - 기존 어드민 디자인 토큰(`--admin-bg`, `#fff`, `--admin-line`, `Pretendard`, `tabular-nums`, 시맨틱 배지) 및 외부 차트 라이브러리 없는 인라인 `ResizeObserver` SVG 차트 적용
  - 5단 관제 레이아웃: 태세 요약·기간 세그먼트(`24시간|7일|30일`), KPI 4카드, 시간대별 추이·서비스별 분포, SID 경보 테이블·네이티브 `<dialog>` 상세 모달(로컬 룰 4종 기본 메타데이터 포함), 외부 유입 IP 테이블(바이트 단위 포맷)·4단계 파이프라인 상태 띠
  - 로딩 · 정상 0건 · API 미연동(404/인증/네트워크 오류) 상태 분리
- **문서·관제 인프라 반영**:
  - `docs/10-passive-ids-pipeline.md` + `docs/images/enshora-ids-flow.{png,excalidraw}` 최신 흐름도 반영
  - `haproxy-01` Fluent Bit `:2020/api/v1/metrics/prometheus` 활성화, 공유 Prometheus 타깃(`infra/monitoring/prometheus/enshora-security-exporters.json`) 등록, 공유 Grafana `6. Passive IDS & Security Pipeline`(`06-passive-ids-security.json`, 14개 패널 + 임계치 가이드선 + SOC/SRE 가이드라인) 실서버 배포 및 화면 검증 완료

## 2. 검증 결과
- `frontend/` `npm run test`: **136 passed, 0 failed** (`security.test.js`, `AdminSecurityPanel.test.js` 포함)
- `frontend/` `npm run build`: **통과** (`AdminSecurityPage` 청크 11.97 kB / gzip 5.26 kB, 768ms)
- 브라우저 점검: 1280px·375px 환경에서 모의 API 응답 기준 레이아웃·모달·기간 전환 동작 확인(2차 CSS 미세 보완 후 모바일 뷰포트 재촬영은 백엔드 연동 시 통합 확인 예정)

## 3. 남은 작업 (어드민·파이프라인 담당자 확인)
- `backend/admin/security/`에서 `GET /api/admin/security/overview?start_date=&end_date=` 응답을 `AdminSecurityPanel.vue` 계약에 맞춰 연결하면 `/security` 화면에 실데이터가 자동 반영됩니다.
