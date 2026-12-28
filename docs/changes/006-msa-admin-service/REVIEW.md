# 관리자 서비스 E1 검증

- 관련 작업은 [관리자 서비스 전환 계획](PLAN.md)과 [관리자 상품 등록 연동 계획](../issue-119-admin-product-integration/PLAN.md)입니다.

## 구현 및 검증

- 독립 관리자 가입·로그인·계정 확인과 대시보드·상품·라이브 방송·주문 조회를 구현했습니다. JWT 발급·검증은 관리자 전용 키·발급자·대상을 사용하며, 조회 요청마다 활성 관리자 계정을 확인합니다.
- `backend/`에서 `ruff format --check user admin video live`와 `ruff check user admin video live`를 통과했습니다. `pytest admin/tests user/tests -q`는 관리자 6개와 이용자 10개가 통과했습니다.
- AC-01을 확인했습니다. `127.0.0.1:8100`에서 관리자 프로세스를 단독 기동해 헬스체크와 OpenAPI 경로 7개를 확인했습니다.
- 별도 임시 MariaDB 13.0.2에 v2 스키마와 테스트 시드, 관리자 DDL을 넣고 제한된 계정으로 실제 HTTP 가입·로그인·조회 5종을 검증했습니다. 팀 DB MariaDB 10.11.14에서는 테이블 생성, 앱 연결 및 조회 SQL을 확인했습니다.
- AC-02는 HAProxy 테스트 환경에서 경로 전환과 기존 이용자 API 응답을 비교할 때 확인합니다. AC-03은 Kafka 컨슈머를 구현하는 Phase 2의 검증입니다.

## 구축 및 문제 확인

- [관리자 테이블 DDL](../../../backend/admin/sql/001_admin_accounts.sql)을 관리자 계정 DB에 적용합니다. 앱의 계정 처리는 `admin_accounts`의 `SELECT`와 `INSERT`, 공유 원본 조회는 `products`·`broadcasts`·`orders`의 `SELECT`를 사용합니다.
- [관리자 환경변수 예시](../../../backend/admin/.env.example)를 기준으로 관리자 전용 DB URL, 토큰 서명 키, 가입키를 설정합니다. `backend/`에서 `python -m uvicorn admin.main:app --host 127.0.0.1 --port 8100`으로 기동하고 `GET /health` 및 `/docs`를 확인합니다.
- 가입 403이면 `X-Admin-Signup-Key`, 조회 401이면 관리자 토큰과 계정 활성 상태, 503이면 응답의 오류 코드와 DB URL·테이블·권한을 확인합니다. 브라우저 직접 호출은 `ADMIN_CORS_ALLOWED_ORIGINS`에 관리자 화면 Origin을 등록합니다.
- HAProxy 연결 시 정확히 `/api/admin`과 `/api/admin/` 하위 경로를 관리자 서비스로 전달하고, 상품 조회 등 이용자 API는 현재 백엔드로 전달되는지 비교합니다. 문제 발생 시 관리자 라우팅만 비활성화하고 전환 계획의 복구 절차를 따릅니다.

## 팀 DB 연결 확인

- 새 스키마 생성 시 발생했던 오류 1044는 작업자가 `enshora_admin`을 생성하고 기존 `team` 계정에 `enshora_admin.*`의 `ALL PRIVILEGES`를 부여해 해소했습니다. 이후 해당 계정으로 `admin_accounts`를 만들고 컬럼·고유 인덱스를 확인했습니다.
- 로컬 앱은 `ADMIN_DATABASE_URL`로 `enshora_admin`을, `ADMIN_SOURCE_DATABASE_URL`로 `enshora`를 사용합니다. 실제 `db-01`에서 계정 테이블을 읽고, 대시보드·상품·방송·주문 조회 SQL을 실행했습니다. 검증 후 관리자 계정은 0건입니다.
- 관리자 7개와 이용자 10개 테스트를 통과했습니다. 실제 계정으로 로그인하는 검증은 첫 관리자 계정이 등록된 뒤 진행합니다.

## 운영 배포 준비

- `GET /api/admin/health`가 관리자 서비스명과 배포 색상을 반환합니다. 두 색상 테스트를 추가했고 관리자·이용자·영상 API 58개와 Ruff 검사를 통과했습니다.
- [관리자 배포 설정](../../../infra/jenkins/README.md)에 Jenkinsfile, systemd 유닛, HAProxy 관리자 경로를 준비했습니다. Jenkinsfile의 셸 블록 7개는 `bash -n`으로 검사했습니다.
- 운영 확인에서 기본 도메인의 이용자·영상 헬스는 `200`, 기본·관리자 도메인의 관리자 헬스는 `404`였습니다. Jenkins 인증 후 `mlo-02/admin` 잡과 폴더 범위의 `enshora-admin-env` Secret file을 등록했습니다. 잡은 운영 슬롯과 HAProxy 맵이 준비될 때까지 비활성 상태입니다.
- 영상 배포 이력에서 Jenkins의 FastAPI Blue·HAProxy 연결을 확인했습니다. FastAPI의 관리자 systemd 유닛 설치, HAProxy 맵 생성·문법 검사·적용은 운영 배포 권한이 있는 세션에서 진행합니다. 관리자 앱은 별도의 첫 계정을 등록한 후 로그인과 조회를 검증합니다.
