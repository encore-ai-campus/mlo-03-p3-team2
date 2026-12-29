# 관리자 Hadoop·Spark 상태와 머신러닝 통계 — REVIEW

- 계획 [PLAN.md](PLAN.md) · 범위 관리자 화면, Admin API, Admin DB 추가 DDL

## 1. 검증 결과

- 백엔드 `ruff format --check user admin video live`와 `ruff check user admin video live` 통과. User 테스트 19건, Admin 테스트 19건 통과.
- 프론트 `npm run test` 42건 통과, `npm run build` 성공.
- Chrome에서 관리자 인증 후 두 탭의 CRUD, 새로고침 이후 저장값, 리포트 필터 재조회, 모바일 너비에서 페이지 가로 넘침 여부를 확인했다. 이 검증에서는 격리된 MariaDB 13.0.2에 DDL을 적용했다.
- AC-01 확인. 신규 API는 기존 관리자 인증을 적용하고 두 CRUD의 생성·상세·부분 수정·삭제와 잘못된 수정 거부를 검증했다.
- AC-02 확인. 테스트 HTTP 응답으로 HDFS·Spark 정상 조회와 YARN 단독 실패를 재현했다. 단위 테스트에서 미설정도 확인했다. 일별 통계에서 실제 0과 미수집 값, 감성 비율을 검증했다.
- AC-03 로컬 확인. 새 쓰기 경로는 설정 테이블만 사용한다. 기존 User·Admin API 회귀 테스트와 프론트 테스트를 실행했다.

## 2. 배포에 필요한 설정

- Admin 대상 MariaDB에 [004_admin_analytics.sql](../../../backend/admin/sql/004_admin_analytics.sql)을 적용한 뒤 새 Admin API와 프론트 버전을 배포한다. 클러스터 읽기 주소는 Admin 배포 환경의 `ADMIN_HDFS_URL`, `ADMIN_YARN_URL`, `ADMIN_SPARK_HISTORY_URL`에 설정한다.
- Gold·ML 적재 키는 `(metric_date, broadcast_key)`다. `metric_date`는 KST 일자, 적재·모델 실행 시각은 UTC로 저장한다. 각 생산자는 자신이 소유한 컬럼만 갱신한다.
- Gold는 판매 수량·배송비 제외 결제 상품 금액·채팅 건수를 제공한다. 감성 결과는 동일 범위의 긍정·중립·부정 건수, 분류 완료·전체 건수, 모델명·버전·실행 시각을 제공한다.
- 생산자가 집계를 종료하고 이벤트가 없음을 확인하면 `0`을 기록한다. 수집하지 않은 항목은 `NULL`을 유지한다. 재적재로 기존 지표가 중복되지 않도록 해당 날짜와 방송 키에 갱신한다.
- 롤백 시 직전 Admin API·프론트 버전을 복구한다. 추가 테이블과 저장 항목은 보존하며 기존 스키마와 호환된다.

## 3. 운영 확인과 협업

- 운영 MariaDB 10.11 적용과 Admin 슬롯에서의 Hadoop·Spark 접속은 확인이 필요하다.
- 인프라·파이프라인 담당과 Gold 적재 잡, 모델 결과 생산자, 갱신 주기를 확정한 뒤 실데이터로 집계일·방송 귀속·결제 수치·감성 응답을 검증한다.
- 신규 탭의 API와 UI는 작업 브랜치에서 검증했다. 운영 배포와 데이터 적재는 진행하지 않았다.

## 4. 실제 클러스터 연동 검증

- 2026-12-29 11:28 KST에 로컬 Chrome → Vue → Admin FastAPI → master-01 경로로 확인했다. HDFS 활성 DataNode 3개와 전체 용량 53.5 GiB, YARN 활성 노드 3/3, Spark History 10건이 화면에 표시됐다.
- 격리 MariaDB의 enshora_admin에만 권한을 부여한 계정으로 두 CRUD와 새로고침 후 조회를 확인했다. 감성 분석 결과는 검증용 데이터다. 운영 Admin 슬롯에서의 접속과 실제 Gold·ML 적재는 별도 확인이 필요하다.
- 운영 반영 완료. 2026-12-29에 Admin 접속 설정으로 대상 `db-01:3306/enshora_admin` 및 MariaDB 10.11을 확인하고 `004_admin_analytics.sql`을 적용했다. 적용 전 세 테이블은 없었으며, 적용 후 모니터링 7개 컬럼·리포트 8개 컬럼·분석 조회본 17개 컬럼을 확인했다. 세 테이블의 기존 행은 없었다. DDL은 기존 운영 테이블과 데이터를 변경하지 않았다.
