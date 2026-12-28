# User의 role 컬럼 제거 — PLAN

- 위험도 R3 · 담당 전희정 · 상태 [구현·운영 스키마 적용 완료](REVIEW.md), 코드 배포 대기
- 범위는 `enshora_user.users.role`과 이를 읽고 쓰는 User 코드다. [007 전용 DB](../007-msa-user-service/PLAN.md)의 Admin·Live 서비스 경계를 따르며, Live와 Admin의 코드·DB는 유지한다.

## 변경 계약

- 가입과 로그인은 User의 일반 회원을 처리한다. User의 로그인 응답·`/api/me`·회원가입 응답과 JWT에 기존 필드 `role: "user"`를 고정한다.
- User 토큰 검증은 서명·만료·발급자·대상과 활성 계정 확인을 유지하며 `role`에 `"user"`만 허용한다. 전환 전에 발급한 유효한 일반 회원 토큰의 계약을 유지한다.
- User 저장소의 `users` SQL에서 `role` 조회·저장을 없앤다. 응답 모델과 DB 읽기 모델을 분리하고, Admin용 테이블을 받는 미사용 옵션을 정리한다.
- 신규 설치용 `003_user_schema.sql`에서 컬럼과 `ck_users_role`을 제거한다. [007 전용 DB 계약](../007-msa-user-service/PLAN.md)에 따라 공용 DB의 데이터를 이관하지 않는다.
- 전용 DB의 컬럼 제거는 이미 적용했다. User 운영 전환에는 `003_user_schema.sql`을 기준 스키마로 사용하며, 일회성 컬럼 제거·복구 SQL은 커밋 이력에 보관한다.

## 적용 순서 · 검증 · 복구

1. User 코드를 먼저 변경하고, 기존 컬럼이 있는 DB와 신규 전용 스키마 양쪽에서 가입·로그인·`/api/me`를 검증한다. 코드와 DDL을 별도로 적용할 수 있어야 한다.
2. 기존 전용 DB를 위한 컬럼 제거 SQL을 작성해 격리 MariaDB에서 검증한다. 운영에서는 User 배포 슬롯의 호환 버전과 컬럼·제약 상태, 전체 행 및 `role`별 건수를 읽기 전용으로 확인한다.
3. 조경호와 롤백 가능한 릴리스를 확인한다. 모든 운영 슬롯이 새 코드와 호환되고 일반 회원 외 역할이 없음을 확인한 뒤, 운영 SQL의 별도 직접 승인(R4)을 받아 User 전용 DB에만 적용한다.
- AC-01: 컬럼이 없는 DB에서 가입·로그인·`/api/me`가 정상 동작한다. 토큰과 User 응답의 `role`은 `"user"`이며 비활성 회원과 잘못된 역할의 토큰은 거부한다.
- AC-02: 기존 일반 회원 토큰과 신규 토큰으로 Live의 좋아요·채팅 인증을 검증한다. 신규 설치 스키마와 기존 전용 DB의 마이그레이션 결과가 일치한다.
- AC-03: 기존 전용 DB의 컬럼 제거 전후에 회원 PK와 행 수, 적용 후 테이블 구조를 확인한다. 운영에서는 별도 승인된 데이터만 사용한다.
- 운영 전환 후 복구는 `003_user_schema.sql`에 호환되는 릴리스와 백업을 사용한다. 일회성 컬럼 변경의 적용·복구 이력은 [REVIEW](REVIEW.md)에 남긴다.
- 검증 명령: `backend/` Ruff 포맷·린트, `python -m pytest user/tests -q`, `python -m pytest live/tests -q`, 격리 MariaDB 마이그레이션·복구 테스트.
- 변경 대상: `backend/user/auth/`, `backend/user/sql/`, `backend/user/tests/`, `SPEC.md`. 구현과 검증 결과는 이 작업의 `REVIEW.md`에 남긴다.
