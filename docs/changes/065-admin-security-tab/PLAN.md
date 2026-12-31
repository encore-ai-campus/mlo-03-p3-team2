# 065-admin-security-tab — 관리자 보안 탭(`/security`) 통합 및 기존 Gold 파이프라인 싱크 계획

- **위험도**: R3 (`enshora_admin` DB 테이블 추가, Spark Gold JDBC 적재, `gw-01` 주기 타이머, Admin API·UI 신설)
- **관련 이슈·PR**: #322(패시브 IDS 수집), #359(보안 메달리온 파이프라인), #361(Admin DB·타이머 협의), #364(통합 구현 요청)
- **담당·협업**: 어드민·프론트(`@naturedevworks`) 주도 통합 / 파이프라인(`@hun117`) · 인프라(`@naelonambul`) 협업

## 1. 목적 및 범위
- 패시브 IDS 보안 Gold(`hourly_summary`, `sid_daily`, `inbound_clients`)를 기존 방송·매출 Gold(`gold_batch.py`, `admin_analytics_results`, 30분 주기)와 동일한 패턴으로 `enshora_admin` DB에 싱크한다.
- 관리자 콘솔(`admin.enshora.kro.kr`) 상단에 **`보안`**(`/security`) 탭을 추가해 침입탐지 업계 표준(SOC/IDS) × `k-style-ui-ux` 원칙으로 직관적인 관제 화면을 통합한다.

## 2. 데이터 · API · UI 계약
- **Admin DB (`backend/admin/sql/010_admin_security.sql`)**: 순수 추가 DDL (KST `event_date` `DATE`, UTC `gold_updated_at DATETIME(6)`, `created_at`/`updated_at`, MariaDB 10.11 + SQLite 테스트 호환)
  - `admin_security_hourly` (`UNIQUE (event_date, hour_kst, target_service)`)
  - `admin_security_sid_daily` (`UNIQUE (event_date, sid, target_service)`)
  - `admin_security_inbound_clients` (`UNIQUE (event_date, orig_h)`)
- **Gold JDBC 싱크 (`pipeline/gold/security_gold.py`, `pipeline/script/submit_security.sh`)**:
  - 기존 `/etc/enshora-gold/admin.env` · Hadoop CredentialProvider(`enshora.admin.db.password`) · `MARIADB_JDBC_JAR` 재사용, `ADMIN_JDBC_URL` 설정 시에만 트랜잭션 배치 `ON DUPLICATE KEY UPDATE` 실행.
  - `gw-01` 타이머(권장): `enshora-security-gold.timer`(`OnCalendar=*-*-* *:10/30:00`)로 기존 `gold-production`(`:00`·`:30`) 종료 직후 독립 실행해 YARN(`9,216 MB`) 충돌 및 장애 전파 차단.
- **Admin API (`backend/admin/security/`)**:
  - `GET /api/admin/security/overview?start_date=&end_date=` (`CurrentAdmin` 인증): 3개 테이블 집계 + 최신 `gold_updated_at` + Prometheus 기준 수집 4단계 상태 반환(`overview.py` 패턴 준수).
- **관리자 UI (`frontend/`)**:
  - `AdminTopbar.vue`의 `ML` 다음 탭 `보안` + `router.js` `/security` 라우트(`requiresAdmin: true`).
  - 기존 토큰(`--admin-bg`, `#fff`, `Pretendard`, `tabular-nums`, 외부 차트 라이브러리 미사용) + `k-style-ui-ux`(핵심 1문장, 브랜드 색 남용 금지, 1색 1뜻 배지, 가짜 차단 버튼 금지) 적용.
  - 5단 구조: ① 보안 태세 헤더·기간 세그먼트(`오늘|7일|30일`) ② 핵심 KPI 4카드 ③ 시간대별 SVG 추이·서비스별 분포 ④ SID 경보 테이블·상세 모달 ⑤ 외부 유입 IP 감시·4단계 수집 상태 띠 (로딩·정상 0건·수집 전·오류 상태 분리).

## 3. 구현 결정 (2026-12-31 코드·실데이터 확인 후)
- **기간**: `sid_daily`·`inbound_clients`가 날짜 단위라 최근 24시간을 정확히 자를 수 없다. `24시간` 대신 KST `오늘`로 표시한다. API 조회 기간은 최대 90일이다.
- **SID 중복**: Gold `sid_daily`는 `msg`까지 묶지만 DB 키에는 `msg`가 없다. 적재 전에 `(event_date, sid, target_service)`로 다시 합산한다.
- **시각**: 최초·최근 탐지 시각은 UTC로 저장하고 화면에서 KST로 표시한다. 세 테이블은 한 트랜잭션에서 같은 `gold_updated_at`으로 저장한다.
- **사라진 집계 정리**: HDFS Gold는 매번 전체를 덮어쓴다. DB에도 옛 행이 남지 않도록 같은 트랜잭션에서 이번에 갱신되지 않은 행을 지운다. 이번 집계에 포함된 날짜 범위 안에서만 지우고, 그보다 오래된 날짜는 보존한다.
- **접근 포트 수**: 날짜별 고유 포트 수는 더할 수 없으므로 기간 내 하루 최댓값을 쓴다.
- **심각도·규칙 번호**: Gold에는 심각도·`gid`·`rev`가 없다. `local.rules` 4종만 화면 데이터 파일에 정의하고, 목록에 없는 SID는 `주의`와 `등록되지 않은 규칙`으로 표시한다.
- **센서 상태**: `up`은 Fluent Bit 응답만 알려주므로 Snort는 최근 10분간 읽은 연결 기록 수로 판단한다. Kafka도 누적 오프셋 대신 최근 10분 증가량을 쓴다.
- **정상 판정**: 경보 0건이어도 집계가 1시간 넘게 멈췄거나 조회 기간에 집계가 없으면 `정상`으로 표시하지 않는다.
- **선반영 UI 재사용**: `1f3c223`의 `/security` 화면을 유지하고 응답 필드 이름(`summary`·`hourly`·`services`·`sids`·`inbound_clients`·`pipeline_status`)을 API 계약으로 쓴다. 60초 자동 갱신, 심각도, 필터·정렬, 전체 서비스, 집계 지연·수집 전 상태를 보완한다.
- **응답 형식**: 이슈 #364의 인계 댓글(2026-12-31 16:40)을 따른다. 수집 단계는 Snort → Fluent Bit → Kafka → Spark Gold, 상태는 `healthy`·`degraded`·`unknown`이다. IP별 `alert_count`는 Gold에 없는 값이라 `null`로 보내고 화면에는 `접근 포트 수`를 표시한다.
- **적용 순서**: DDL → 파이프라인·타이머 → Admin API → 프론트엔드. 운영 적용은 이 브랜치 구현과 별도로 승인받는다.

## 4. 데이터 호환성 및 롤백 절차
- **호환성**: 기존 `admin_analytics_results`·`run_cycle.sh`·`submit.sh`를 수정하지 않는 순수 추가 구조이며, `ADMIN_JDBC_URL` 미설정 시 HDFS 단독 모드를 유지한다.
- **롤백**: `enshora-security-gold.timer` 중지 → `admin_security_{hourly,sid_daily,inbound_clients}` 3개 테이블 `DROP TABLE` → 브랜치/PR 되돌리기.

## 5. 검증 계획
- 백엔드: `ruff format --check` / `ruff check` (`user admin video live`), `pytest admin/tests -q`
- 프론트엔드: `npm run test`, `npm run build`, 브라우저에서 `/security` 및 기존 관리자 탭 통합 확인
- 파이프라인: `bash -n pipeline/script/submit_security.sh`, `test_security_medallion.py` 실행
