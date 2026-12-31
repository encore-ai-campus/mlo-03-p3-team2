# 065-admin-security-tab — 구현 결과

- 위험도 R3 · 관련 이슈 #364 · 검증일 2026-12-31 · [계획](PLAN.md)
- 상태: **구현·로컬 검증 완료, 운영 적용 전**

## 1. 구현 내용
- **DB**: `010_admin_security.sql`에 시간별·규칙별·외부 IP별 집계 테이블 3개를 추가했다.
- **Gold 적재**: `security_gold.py`가 HDFS 저장을 마친 뒤 세 테이블을 한 트랜잭션으로 저장한다. `ADMIN_JDBC_URL`이 없으면 기존처럼 HDFS에만 저장한다.
- **예약 실행**: `enshora-security-gold.{service,timer}`를 추가했다(매시 10분·40분).
- **API**: `GET /api/admin/security/overview`가 이슈 #364 인계 댓글의 형식으로 기간 집계와 Snort·Fluent Bit·Kafka·Spark Gold 상태를 반환한다. 지표 조회에 실패한 단계만 `unknown`이 된다. IP별 `alert_count`는 Gold에 없어 `null`이다.
- **화면**: 먼저 올라온 `/security` 화면(`1f3c223`)에 60초 자동 갱신, 심각도·필터·검색·정렬, 전체 서비스, 집계 지연·수집 전 상태를 더했다. 경보와 연결 트래픽은 단위가 달라 전환해서 보여준다.
- **관제 설정(조경호)**: Fluent Bit 지표를 Prometheus 대상에 등록하고 Grafana `5. Passive IDS & Security Pipeline` 대시보드를 추가했다. 운영 서버에 반영하고 화면을 확인했다고 기록되어 있다.

## 2. 검증 결과
- **백엔드**: `ruff format --check`·`ruff check` 통과, `admin/tests` 68개 통과
- **프론트엔드**: 테스트 144개 통과, 빌드 통과
- **파이프라인**: `ruff`·`bash -n` 통과, 테스트 7개 통과·4개 건너뜀(로컬에 PySpark·Java 없음)
- **브라우저**: 임시 SQLite의 예시 집계로 1280px·375px에서 기간 전환, 서비스 필터, 상세 모달, 오류 화면을 확인했다. 수집 상태 4단계는 실제 Prometheus를 읽기 전용으로 조회해 확인했다. Spark Gold는 타이머 적용 전이라 `확인 필요`로 표시됐다.
- **검토 중 수정**: DDL의 `UNSIGNEDNOT NULL` 오타는 SQLite 테스트를 통과했지만 MariaDB에서는 실패하므로 고쳤다. DB 적재 오류의 원인을 숨기던 예외 처리도 제거했다.

## 3. 확인하지 못한 것
- MariaDB에서 DDL 실행과 API 조회
- `gw-01`에서 Spark 변환 테스트 4개, JDBC 적재, 타이머 실행
- 실제 집계 데이터로 표시한 운영 화면

## 4. 운영 적용 순서
PR을 병합하면 Admin API와 프론트엔드가 자동 배포되므로 1번은 **병합 전에** 끝낸다.

1. `enshora_admin`에 `010_admin_security.sql`을 적용하고 Gold 접속 계정의 쓰기 권한을 확인한다.
2. `gw-01`에 `security_gold.py`, `submit_security.sh`와 유닛 2개를 옮기고 Spark 테스트를 실행한다.
3. `sudo systemctl start enshora-security-gold.service`로 한 번 실행해 세 테이블의 건수를 확인한 뒤 타이머를 켠다.
4. PR 병합으로 배포된 `/security` 화면을 확인한다.

문제가 생기면 타이머를 끄고 이전 API·화면으로 되돌린다. 테이블 삭제는 별도 승인을 받는다.
