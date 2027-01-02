# Live 쓰기 전환 — PLAN

- 위험도: R3 | 담당: 이세훈 | 상태: [운영 전환 완료](REVIEW.md) (Admin 집계·크롤러 API 확인 남음)
- [005 계획](../005-msa-live-service/PLAN.md) AC-03의 실행 계획이다. 이 전환이 끝나면 005의 [007](../007-msa-user-service/PLAN.md) 선행 조건을 완료한 것으로 본다(006은 별도).

## 1. 목적과 범위
- 목적: 방송·좋아요·채팅·스튜디오 쓰기를 Live(`enshora_live`) 한 곳으로 모은다.
- 제외 범위: MediaMTX 화면 연동, 녹화·다시보기, 크롤러 방송-상품 연결 API, User 원본 삭제(007), `enshora-mariadb-source` 변경. 앞의 세 가지는 각각 별도 변경으로 진행한다.

## 2. 현재 상태 (2026-12-28 확인)
- `enshora`와 `enshora_live`의 방송 관련 6개 테이블이 모두 0건이고 체크섬도 같아 이관이 필요 없다.
- 채널 3개(컬리·CJ더마켓·오아시스)와 카테고리 `food`를 `enshora_user`와 같은 ID로 `enshora`·`enshora_live`에 등록했다.
- User v2가 배포돼 상품·카테고리·채널 조회가 정상이다.
- HAProxy의 `is_live` 반영으로 기존 P2P 송출은 중단됐다. MediaMTX 화면 연동 전까지 웹 송출이 없는 상태를 허용한다(작업자 결정).

## 3. 변경 계약
- 방송 생성 `POST /api/live/broadcasts`와 세션 시작·수정·종료는 관리자 사이트(`admin.enshora.kro.kr`) 로그인만 허용한다. Live가 토큰을 Admin `/api/admin/me`에 확인하며, 미로그인·일반 회원은 401이다. 조회·좋아요·채팅은 그대로다.
- 채널·카테고리 원본은 User(`enshora_user`)에 두고 `003_catalog.sql`로 Live에 복사한다. CDC 자동 반영은 별도 변경으로 미룬다. 007 전환 전에는 `enshora`에도 같은 ID로 등록한다.
- 검색 `/api/live/broadcasts/search`를 Live로 보낸다. User의 기존 쓰기 경로(`POST /api/broadcasts/*/likes`·`/chat`, `/api/studio/*`)는 HAProxy에서 410으로 차단하고 조회는 유지한다.

## 4. 작업 순서
1. **이세훈** — Live 권한 검사와 HAProxy 규칙을 준비한다.
2. **전희정** — User v2를 배포해 회원가입·로그인·`/api/me`를 확인하고 채널·카테고리를 등록한다.
3. **전환(함께)** — 크롤러를 멈추고 `003_catalog.sql`을 적용한 뒤 `004_verify.sql`로 양쪽 0건을 확인한다. 데이터가 생겼으면 `002_import.sql`을 먼저 적용한다.
4. **이세훈** — Jenkins `enshora-live-env`를 `DB_READ_ONLY=false`, `ADMIN_API_BASE_URL=https://enshora.kro.kr/api/admin`으로 바꾸고 `live` 라벨로 배포한다. 이어서 HAProxy를 반영한다(조경호 공유).
5. **이자연** — 관리자 화면을 `/broadcasts*`에서 `/live/broadcasts*`(목록은 `items`)로, Admin API의 방송 목록을 Live 조회로 바꾼다. 그 전까지 관리자 방송 목록은 비어 보인다.

## 5. 인수 조건
- AC-01: 외부에서 관리자 방송 생성 → 채팅·좋아요 → 세션 종료가 되고 `enshora_live`에만 기록된다.
- AC-02: 권한 없는 방송 생성·세션 제어는 401, User의 기존 쓰기 경로는 차단된다.
- AC-03: `enshora.live.*` 토픽에 이벤트가 한 번씩만 발행되고 Admin 집계 건수와 일치한다.

## 6. 영향과 복구
- 크롤러는 `enshora`에서 방송을 찾으므로 방송-상품 연결 API가 준비될 때까지 적재를 멈춘다. 008의 상품 저장 부분은 먼저 진행할 수 있다.
- User 상품의 방송 링크는 전환 후 비어 있다. 007의 방송 토픽 조회본으로 복구한다.
- 실패하면 `DB_READ_ONLY=true`로 쓰기만 멈추고 조회를 유지한다. 쓰기가 시작된 뒤 User로 되돌리려면 쓰기 중지·역동기화·건수 대조를 별도로 승인받는다.
- 검증: AGENTS.md 5장의 백엔드 명령, `python -m pytest live/tests -q`, `haproxy -c`.
