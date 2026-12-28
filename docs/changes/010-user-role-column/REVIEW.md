# User의 role 컬럼 제거 — REVIEW

- 관련 계획 [010 PLAN](PLAN.md)
- 상태 · 구현 및 운영 전용 스키마 적용 완료 · User 코드 배포 대기

## 구현

- User 저장소의 `users.role` 조회·저장을 제거했다. 가입·로그인·`/api/me`와 JWT는 `role: "user"`를 유지한다. 기존 일반 회원 토큰은 서명·만료·발급자·대상과 활성 계정 확인을 거쳐 계속 사용할 수 있다.
- [신규 설치 DDL](../../../backend/user/sql/003_user_schema.sql)에서 컬럼과 `ck_users_role`을 제거했다. 선택 이관 SQL은 과거 일반 회원의 ID를 보존하며 다른 역할이 있으면 적재 전에 중단한다.
- 기존 전용 DB용 [적용 SQL](../../../backend/user/sql/008_drop_user_role.sql)과 [복구 SQL](../../../backend/user/sql/009_restore_user_role.sql)을 준비했다. Live·Admin 인증 코드는 그대로 유지한다.

## 검증 결과

- `backend/`의 Ruff 포맷 검사·린트 통과. User 19개, Live 22개 테스트 통과.
- 기존·신규 스키마 양쪽에서 회원가입, 로그인, `/api/me`, 토큰의 고정 역할, 기존 토큰 호환, 다른 역할의 토큰과 비활성 회원 거부를 확인했다. 선택 이관의 관리자 행 차단과 주문 스냅샷 보존도 확인했다.
- 격리 MariaDB 11.4.8에서 적용·복구 SQL을 실행했다. 기존·신규 토큰 모두 Live 인증과 User `/api/me`를 통과했고, 이관된 테이블 구조가 신규 DDL과 일치했다. 복구 후 기존 회원 ID와 기본 역할·CHECK 제약을 확인했다.

## 운영 적용

- `db-01`의 MariaDB 10.11.14에서 두 User 슬롯의 접속 대상이 공용 `enshora`이고 `enshora_user.users`가 비어 있음을 확인했다. 현재 운영 슬롯에서 사용하지 않는 전용 스키마에 작업자 승인으로 `008_drop_user_role.sql`을 적용했다.
- 적용 후 `enshora_user.users.role`과 `ck_users_role`은 각각 0건, 회원 행은 0건, 전용 테이블은 12개로 확인했다. 공용 `enshora.users.role`은 유지됐다.
- User 코드는 배포하지 않았다. 전용 DB로 전환할 때는 두 슬롯 모두 이 변경을 포함하는 릴리스를 사용한다.
