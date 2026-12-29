# 005 Live 서비스 검증 결과

- [PLAN](PLAN.md) · `feat/live-api-phase2` · AC-01·AC-02 통과. AC-03 운영 쓰기 인계는 [010](../010-live-write-cutover/REVIEW.md)에서 완료했다.

## Phase 1 구현 및 검증
- `backend/live/`에 독립 FastAPI를 구성했다. User·Video Python 모듈을 가져오지 않는다.
- 방송 목록·검색·상세·생성, 좋아요, REST·WebSocket 채팅, 스튜디오 조회·세션 시작·수정·종료를 구현했다.
- 신규 방송은 `title`, `channel_id`, `category_id`가 필요하다. `route_key`를 `uuid4().hex`로 발급해 INSERT 한 번으로 저장한다. 내부 숫자 `id`는 DB가 발급한다.
- 공유 DB에는 기본값 `DB_READ_ONLY=true`를 적용했다. 쓰기 API는 503을 반환하고 채팅은 읽기만 허용한다.
- User 코드, 실제 `.env`, 기존 DB 데이터·스키마, HAProxy·Jenkins·VM 설정은 변경하지 않았다.
- `backend/`에서 `python -m ruff format --check user admin video live`와 `python -m ruff check user admin video live` 통과.
- `python -m pytest live/tests -q` 12개, `python -m pytest user/tests -q` 10개 통과. Starlette가 테스트용 httpx 사용에 대한 지원 중단 예정 경고를 출력했다.
- SQLite에서 User 회원가입·로그인 후 발급된 JWT로 Live 좋아요와 WebSocket 채팅 전송을 확인했다.
- 신규 UUID 경로의 상세·채팅 조회, 스튜디오 세션 시작, 검색 결과의 `broadcast_key`와 기존 숫자 경로를 검증했다.
- 프론트 `chatSocket.test.js` 3개 통과. 실제 브라우저 연동은 후속 작업이다.
- 로컬 Uvicorn에서 헬스 경로 3개, 방송 목록·검색·스튜디오 목록 모두 200을 확인하고 종료했다.
- 공유 MariaDB에 방송·세션이 없어 상세 조회와 쓰기 흐름은 v2 스키마와 시드를 적용한 메모리 SQLite에서 검증했다.

## Phase 2 로컬 검증
- [전용 스키마](../../../backend/live/sql/001_schema.sql)를 격리된 MariaDB 11.4에 적용하고 v2 시드 이관 후 원본 6개 테이블의 체크섬 일치를 확인했다.
- 로컬 User와 Live를 각각 별도 DB로 실행해 상품 상세의 기존 방송 링크, 회원가입·로그인, 좋아요와 REST·WS 채팅을 검증했다.
- 실제 상품 토픽의 12건을 로컬에 재생했다. 첫 적용 12건, 재적용 0건, 삭제 상태 3건을 확인했다. 운영 그룹 참여 및 오프셋 커밋은 없었다.
- Ruff 포맷·린트 통과. Live 20개, User 10개, Video 44개 통과. 오프셋 커밋 순서는 모의 소비자로 검증했다.

## Phase 2 실서버 적용 및 E2E
- 작업자 승인 후 `.169` MariaDB 10.11.14에 `enshora_live`를 만들고 기존 `team@%`에 해당 DB 권한만 추가했다. 원본 6개와 조회용 4개 테이블을 생성했다. 서비스 간 FK는 0개다.
- `002_import.sql`과 `003_catalog.sql`을 한 트랜잭션으로 적용했다. 실서버 원본 6개 테이블은 모두 비어 있었고 [건수·체크섬 대조](../../../backend/live/sql/004_verify.sql)도 일치했다.
- 로컬 Live 설정의 `DB_NAME`만 변경했다. API 읽기 전용을 유지하고 헬스·목록·검색·스튜디오 목록 200을 확인했다.
- `.180:8083`에서 [전용 커넥터](../../../backend/live/sync/connector.example.json) 검증 오류 0건. `enshora-live-mariadb-source`(서버 ID `184056`, 이력 토픽 `schema-changes.enshora-live`)를 등록했다. 기존 4개와 신규 커넥터·태스크 모두 RUNNING이며 신규 소스의 binlog 위치 저장도 확인했다.
- 승인된 테스트 방송·상품 연결·채팅·좋아요 각 1건으로 `enshora.live.{broadcast,broadcast-product,chat,like}.v1` 생성 이벤트와 키를 검증했다. 키는 각각 `id`, `broadcast_id`, `id`, `broadcast_id+user_id`다.
- 테스트 식별자 `live-e2e-1798452590418`로 4건만 정리했다. 삭제 4건·Tombstone 4건 수신 후 6개 테이블 건수·체크섬을 재확인했다. Kafka 이력과 자동 증가 번호는 유지했다.
- 상품 소비자 `enshora-live-product-catalog-v1`을 한 번 실행해 파티션 0의 12건을 반영하고 다음 오프셋 12를 확인했다. 파티션 1은 비어 있었다. 상품 조회본은 활성 0건, 삭제 상태 3건이다.
- 배포 시 상품 소비자를 상시 실행하고 채널·카테고리 변경 시 `003_catalog.sql`로 갱신한다. User와 Live가 같은 토픽에 발행하므로 쓰기 주체 전환 전 최종 동기화와 중복 발행 여부를 확인한다.
- 복구 시 Live 전용 소비자·커넥터만 중단하고 기존 User 경로를 유지한다. 공유 DB 복귀는 Phase 1 코드와 설정을 함께 복구하고, 쓰기 인계 후에는 역동기화를 검증한다.

## 전용 VM 준비
- `.163` PC에 `mediamtx-01`(`192.168.0.173`, 1 vCPU·RAM 4GB, 브리지드)을 만들고 MediaMTX `v1.23.0`을 `mediamtx` 계정의 systemd 서비스로 설치했다.
- 다른 PC에서 `8889/TCP` 연결과 WHIP `OPTIONS` 204를 확인했다. 송출·시청 제한은 두지 않았다.
- `.20`의 브라우저 카메라로 약 84초 송출하고 `.21`에서 `8189/UDP`로 시청했다(AV1·Opus).
- `.20` 브라우저에서 합성 영상(H.264 640×360·Opus)을 송출하고 같은 브라우저로 시청했다. 8초간 30 FPS, 패킷 손실 0이었다. 관리자 화면 연동, HTTPS 송출, 외부망 시청, 녹화는 아직 검증하지 않았다.

## 배포 설정 (서버 반영 전)
- `infra/jenkins/live/`에 단일 VM 배포 Jenkinsfile과 API·상품 동기화 systemd 유닛을, `haproxy.cfg`에 `is_live` 분기를 작성했다. 검색 경로는 User에 유지한다.
- 셸 문법과 모의 실행으로 정상 배포, API·동기화 실패 시 직전 릴리스 복구를 확인했다. Jenkins 실행, systemd 유닛, `haproxy -c`는 서버 반영 때 검증한다.
- `mediamtx-01`에 Python 3.14, `enshora-live` 계정, 배포 폴더, systemd 유닛을 설치하고 Jenkins에 `live` 작업(비활성)과 자격 증명을 등록했다. SSH 서버 전역 등록 권한이 없어 폴더의 SSH 키로 배포한다.
- PR 149·155로 Live를 읽기 전용으로 배포하고 HAProxy에 `/api/live/*`를 연결했다. 외부 헬스·조회 200, 쓰기 503과 상품 동기화를 확인했다. 쓰기 전환은 [010](../010-live-write-cutover/PLAN.md)에서 진행한다.

## 남은 작업
- 프론트는 생성 폼에 채널과 카테고리를 추가하고 방송 URL에 응답의 `route_key`를 사용해야 한다. 방송 유형과 실제 송출 상태·동시 시청자 수를 구분해야 한다.
- 채팅은 단일 워커 기준이다. 방송 생성·세션 제어의 권한 정책은 운영 공개 전 확정한다.
- 기존 세션 시작은 즉시 `publishing`을 기록한다. 실제 수신 확인과 녹화는 MediaMTX 연동 때 적용한다.
