# 065-admin-security-tab — 구현 결과

- 위험도 R3 · 관련 이슈 #364 · 검증일 2026-12-31 · [계획](PLAN.md)
- 상태: **운영 배포·타이머 적용 완료** (PR #366, 2026-12-31)

## 1. 구현 내용
- **DB**: `010_admin_security.sql`에 시간별·규칙별·외부 IP별 집계 테이블 3개를 추가했다.
- **Gold 적재**: `security_gold.py`가 HDFS 저장을 마친 뒤 세 테이블을 한 트랜잭션으로 저장한다. 이번 집계의 날짜 범위에서 갱신되지 않은 옛 행은 같은 트랜잭션에서 지운다. `ADMIN_JDBC_URL`이 없으면 기존처럼 HDFS에만 저장한다.
- **예약 실행**: `enshora-security-gold.{service,timer}`를 추가했다(매시 10분·40분).
- **API**: `GET /api/admin/security/overview`가 이슈 #364 인계 댓글의 형식으로 기간 집계와 Snort·Fluent Bit·Kafka·Spark Gold 상태를 반환한다. 지표 조회에 실패한 단계만 `unknown`이 된다. IP별 `alert_count`는 Gold에 없어 `null`이다.
- **화면**: 먼저 올라온 `/security` 화면(`1f3c223`)에 60초 자동 갱신, 심각도·필터·검색·정렬, 전체 서비스, 집계 지연·수집 전 상태를 더했다. 경보와 연결 트래픽은 단위가 달라 전환해서 보여준다.
- **관제 설정(조경호)**: Fluent Bit 지표를 Prometheus 대상에 등록하고 Grafana `5. Passive IDS & Security Pipeline` 대시보드를 추가했다. 운영 서버에 반영하고 화면을 확인했다고 기록되어 있다.

## 2. 검증 결과
- **백엔드**: `ruff format --check`·`ruff check` 통과, `admin/tests` 70개 통과
- **프론트엔드**: 테스트 155개 통과, 빌드 통과
- **파이프라인**: `ruff`·`bash -n` 통과, `gw-01`의 Spark 4.1.4에서 테스트 13개 모두 통과
- **MariaDB 10.11.14**: `gw-01`의 임시 DB에서 확인하고 정리했다. 운영 DB·HDFS·YARN은 사용하지 않았다.
  - DDL을 두 번 적용해도 오류가 없었다.
  - JDBC로 1,005행을 적재했다. 재실행해도 행이 늘지 않았고, 사라진 항목은 지워졌으며 범위 밖 과거 날짜는 남았다.
  - 저장이나 삭제 중 실패하면 세 테이블이 모두 이전 상태로 돌아갔다.
  - API의 오늘·7일·30일·90일 합계가 적재한 값과 같았다.
- **브라우저**: 임시 SQLite의 예시 집계로 1280px·375px에서 기간 전환, 서비스 필터, 상세 모달, 오류 화면을 확인했다. 수집 상태 4단계는 실제 Prometheus를 읽기 전용으로 조회해 확인했다. Spark Gold는 타이머 적용 전이라 `확인 필요`로 표시됐다.
- **운영 1회 실행(2026-12-31 17:41 KST)**: `enshora_admin`에 테이블 3개를 만들고 `gw-01`에서 보안 Bronze·Silver·Gold를 한 번 실행했다. 85초 걸렸고 세 단계 모두 성공했다. HDFS와 DB의 건수·합계가 같았다(시간별 72행, 규칙별 4행, 외부 IP 14행, 경보 4건, 연결 148,210건).
- **운영 배포(2026-12-31 17:50 KST)**: PR #366 병합 후 관리자 화면과 보안 API가 새 버전으로 바뀐 것을 확인했다. API는 로그인하지 않으면 401을 반환한다.
- **검토 중 수정**: DDL의 `UNSIGNEDNOT NULL` 오타는 SQLite 테스트를 통과했지만 MariaDB에서는 실패하므로 고쳤다. DB 적재 오류의 원인을 숨기던 예외 처리도 제거했다.
- **재검토 중 수정**: 재집계에서 사라진 행이 DB에 남는 문제, 수집 상태를 모를 때 API가 `normal`을 반환하는 문제, 401·403 뒤에도 이전 집계가 보이는 문제를 고쳤다. Grafana 2번의 `Gold 데이터 신선도`에서는 보안 Gold를 제외했다. 보안 작업이 돌면 방송 Gold의 지연이 가려지기 때문이다.

## 3. 확인하지 못한 것
- 타이머의 자동 실행 결과(첫 실행 예정 2026-12-31 18:10 KST)
- 운영 데이터의 한글 `msg`(현재 규칙 메시지에 한글이 없음)
- 수정한 Grafana 2번 대시보드의 운영 반영
- 로그인한 운영 `/security` 화면의 실제 집계 표시

## 4. 운영 적용 결과
1. `enshora_admin`에 `010_admin_security.sql`을 적용했고, Gold 접속 계정의 권한을 확인했다.
2. `gw-01`에 보안 파이프라인 파일과 유닛 2개를 배치했다.
3. 보안 Gold를 한 번 실행해 세 테이블의 건수를 확인했다.
4. PR #366을 병합해 Admin API와 프론트엔드를 배포했다.
5. `enshora-security-gold.timer`를 켰다. 매시 10분·40분에 실행한다.

배치 전 파일과 HDFS 보안 Silver·Gold는 `gw-01`의 `/home/hadoop/enshora-timers-01/backup-security-20261231T083932Z/`에 있다. 문제가 생기면 `sudo systemctl disable --now enshora-security-gold.timer`로 타이머를 끄고 이전 API·화면으로 되돌린다. 테이블 삭제는 별도 승인을 받는다.
