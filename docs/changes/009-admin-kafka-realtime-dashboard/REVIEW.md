# 관리자 Kafka 실시간 대시보드 검토

## 구현 결과

### 2026-12-28 배포 및 주문 경로 확인

- #153(672cd3d) 배포 결과 backend #238·#239에서 기존 app.main:app 감지. backend #238과 admin #17 Green 전환, 후속 #239와 #18 Blue 전환 성공. 양쪽 API 헬스 정상.
- 공개 HTTPS API로 테스트 계정 3과 주문 3(결제 대기 1,000원), 품목 3을 생성했다. 공용 DB와 주문 토픽 파티션 1 오프셋 0, 품목 토픽 파티션 0 오프셋 2에서 동일 주문을 확인했다.
- Kafka 수신 이후 관리자 DB는 확인 시점에 주문 2건, 체크포인트 0건이었다. 관리자 집계 갱신은 별도 점검이 필요하다.

- #151 태그로 frontend #241 전환 성공. backend #236은 Green 재시작 후 8000 연결 실패, admin #15는 #152 체크아웃으로 배포 생략.
- 기존 app.main:app 유닛과 새 user 패키지 호환을 위해 해당 실행 설정일 때만 릴리스 내부에 진입점을 생성한다. 임시 경로에서 두 모듈의 FastAPI 객체 동일성과 주문 경로를 확인했다. 서버의 실제 모듈은 배포 로그에서 확인한다.

- 공용 개발 enshora_admin에 002_admin_realtime.sql 9개 테이블 적용 후 최초 적재 완료. 상품 1건, 주문·품목 각 2건과 초기화 시각을 재조회했다.
- backend 복합 라벨 조건 수정 후 3개 잡의 정규식을 Python으로 각 32개 조합에 대조했다. Ruff 101개 파일, user/admin 테스트 24건, 프론트 38건 및 빌드 통과.

- Jenkins admin #14, backend #235는 32459698의 jenkins/merge/150/none 태그 때문에 Deploy를 건너뛰고 SUCCESS로 종료했다. 신규 배포는 미검증이다.
- HAProxy 경유 GET /api/orders, /api/cart는 404였다. 양쪽 8000 서버 OpenAPI에 주문·장바구니 경로가 없었다. 관리자 헬스는 Blue 200, Green 직접 조회 404였다.
- 로컬 FastAPI TestClient → 공용 개발 MariaDB → 실제 Kafka 경로에서 가입 201, 로그인 200, 장바구니 추가 200, 주문 생성 201을 확인했다. 사용자 2, 주문 2(pending, 1,000원), 품목 2를 생성했다. 재고 0인 테스트 상품 999904도 주문이 가능했다.
- 두 주문 토픽 각각 파티션 0, 오프셋 1의 생성 이벤트에서 주문 번호·금액과 품목의 주문 ID·상품 ID·수량을 대조했다. 배포 서버를 통한 주문은 남아 있다.

- 개발 Kafka 토픽 6개 확인. 상품·방송·채팅·좋아요에서 CDC 본문을 읽었다. 처음 비어 있던 주문·주문 품목 토픽도 2026-12-28 공용 개발 DB에서 신규 이벤트 수신을 확인했다.
- `enshora`에 테스트 주문 `CDC-DEV-e6951cf582da`(ID 1, pending, 1,000원)과 품목(ID 1, order_id 1, 상품 999904, 수량 1)을 한 트랜잭션으로 등록했다. 비활성 사용자 1, 채널·상품 각 999904도 함께 생성해 남겨 두었다.
- `enshora.commerce.order.v1`과 `enshora.commerce.order-item.v1` 모두 파티션 0, 오프셋 0에서 생성 이벤트(op=c)를 읽고 원본 DB·테이블과 주문 연결을 대조했다. 검증 범위는 Kafka 수신까지다.
- 로컬 임시 MariaDB 13.0에서 scripts/db/temp_admin_metrics.sql 실행으로 9개 테이블 생성, 상품 3·방송 2·채팅 3·좋아요 8·주문 3·결제 2·매출 30,000원 확인. 재실행은 오류 1644로 중복을 차단했고 집계값은 동일했다. 초기화 표시와 오프셋은 각 0건이다. 이 SQL은 Kafka 이벤트를 생성하지 않는다.

- 관리자 DB에 source baseline, 엔티티 상태, topic·partition checkpoint를 저장하고 Kafka DB 커밋 후 broker offset을 동기 커밋한다.
- Dashboard API가 관리자 DB projection을 읽고 채팅·좋아요와 최근 Kafka 처리 지연을 반환한다. 관리자 화면은 2초마다 갱신한다.
- Jenkins가 관리자 API와 Kafka worker의 systemd unit을 설치하고 재시작한다. 테이블 생성과 최초 적재는 배포 전에 별도로 수행한다.
- 결제 완료 매출은 paid 주문의 `total_amount`로 집계한다. order-item projection은 별도 저장하고 현재 매출에 중복 합산하지 않는다.

## 로컬 검증

- `python -m ruff format --check user admin video live` — 통과 (77 files)
- `python -m ruff check user admin video live` — 통과
- `python -m pytest user/tests -q` — 통과 (10 passed)
- `python -m pytest admin/tests -q` — 통과 (14 passed)
- Frontend Node test runner — 통과 (38 passed)
- Vite production build — 통과
- Jenkins HAProxy health 검사 Python 코드 — 구문 검사, 정상 health 응답, 불일치 진단 로컬 확인 통과

검증은 Windows 개발 환경에서 실행했다. 기존 Starlette `httpx` deprecation warning 1건은 남아 있다.

## 운영 적용 전후 확인

- 아직 운영 DB 초기화, Jenkins 실행, systemd worker 기동, Kafka consumer group 연결은 수행하지 않았다.
- HAProxy health 검사에서 f-string 안의 작은따옴표가 셸 문자열을 끊어 `NameError`가 발생하던 문제를 수정했다. 상태·서비스·색상을 변수로 읽어 진단 문자열에 사용한다. 운영 Jenkins 재실행은 아직 확인하지 않았다.
- 수정 전 admin #10은 Green SSH 접속 후 관리자 DB 사전 검사에서 실패했다. 전환은 실행되지 않았고 후속 색상 검사에서 Blue가 반환됐다.
- 수정 후 배포 실패 시 전환과 후속 검사를 건너뛴다. [최초 구축 절차](../../kafka/admin.md)에 따라 DDL과 초기 적재를 분리했다.
- 분리 후 Ruff 포맷·검사와 user/admin 테스트 24건 통과. 기본 캐시 경로에 쓰지 못해 별도 임시 경로를 사용했다. 운영 DDL·초기 적재 및 변경된 Jenkins 실행은 미검증이다.
- 배포 후 두 FastAPI 서버에서 worker 상태를 확인하고 Kafbat consumer group lag를 대조한다.
- 실제 채팅·좋아요 변경 후 5초 이내 Dashboard 반영은 운영에서 측정해야 한다. 결제 완료 주문 토픽에 테스트 가능한 실제 이벤트가 없으면 매출 E2E도 미검증으로 남긴다.
- 2026-12-29 Jenkins Admin #32는 PR #162의 `jenkins/merge/162/none` 태그로 Deploy·Switch를 건너뛰었다. `.167`·`.168`의 Admin health는 각각 Blue·Green으로 200 응답했다.
- Kafbat에서 `enshora-admin-realtime-v1`은 확인 시점에 `PREPARING_REBALANCE`, 구성원 2, 할당 토픽·파티션 0이었다. 새 목록 그룹 `enshora-admin-realtime-v1-lists-v1`은 목록에 없었다. 두 서버의 22번 포트는 열려 있지만 개발 PC SSH 인증이 거절되어 `journalctl`의 DB 오류와 리밸런스 원인은 아직 확인하지 못했다.
- Kafka Connect REST 읽기 결과, 기존 `enshora`와 `enshora_live` 소스는 실행 중이고 `enshora_user` 상품·주문 테스트 소스 두 개는 중지 상태였다. 실제 `enshora_user` 소스 커넥터는 없어서 새 제품·주문 이벤트의 Admin 집계는 아직 막혀 있다.
- 사용자가 공유한 `.167` 로그에는 `enshora.live.chat.v1` 파티션 1 offset 0에서 SQLAlchemy·PyMySQL 실행 실패가 보인다. worker는 DB 처리 예외를 다시 던지고 Kafka commit은 그 다음에 하며 systemd는 실패 시 3초 뒤 재시작하므로 같은 offset이 반복되는 흐름과 맞는다. PyMySQL 최종 오류 문장이 없어 DB 실패 원인은 아직 특정되지 않았다.
- 추가로 공유된 `.168` 로그(01:24~01:26)는 `enshora.live.like.v1` 파티션 2 offset 0이 반복되지만, 첨부 파일이 `_read_query_result` 호출에서 끝나 MariaDB 오류 코드와 메시지는 없다. 따라서 `updated_at` 변환 문제(예: 1292)는 아직 확정할 수 없다. 현재 브랜치 worker에는 숫자 timestamp 변환이 있고 회귀 테스트가 통과했지만, Jenkins #32는 배포를 생략해 서버 반영 여부는 확인되지 않았다.

- `.167`의 추가 로그에서 채팅·좋아요 `updated_at`에 16자리 마이크로초 타임스탬프를 저장할 때 MariaDB 오류 1292가 발생함을 확인했다. 주문 품목의 실패 원인과 `.168`의 최종 오류 코드는 별도 확인이 필요하다. 수정 배포 후 실패 오프셋부터 재처리하고 체크포인트 및 대시보드 반영을 확인한다.

## 호환성 및 롤백

- 원본 테이블은 변경하지 않고 관리자 DB에 `admin_realtime_*` 신규 테이블만 추가한다.
- 장애 시 HAProxy를 이전 관리자 API 슬롯으로 복귀시키고 worker를 중지한다. Dashboard API와 frontend는 같은 버전으로 함께 롤백한다.
- 롤백 중 새 집계 테이블이나 offset checkpoint를 삭제하지 않는다.
