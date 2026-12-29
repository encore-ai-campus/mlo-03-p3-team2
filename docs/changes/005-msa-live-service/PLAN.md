# 005 Live 서비스 분리와 MediaMTX 연동 계획

- R3 · 이세훈 · [Phase 2 DB·CDC 실서버 검증 완료](REVIEW.md). 운영 DB 생성·권한·스키마 적용과 테스트 4건 정리는 작업자 승인 후 진행했다. 운영 쓰기 인계는 [010](../010-live-write-cutover/REVIEW.md)에서 완료했다.
- [MSA 전환 가이드](../MSA-MIGRATION-GUIDE.md)와 [004 검증 결과](../004-msa-video-service/REVIEW.md)를 따른다. 005·006 완료 후 007에서 User 원본을 정리한다.
- `backend/user/`, 기존 `enshora` DB, `infra/jenkins/backend/Jenkinsfile`, `enshora-mariadb-source`는 변경하지 않는다. 서비스 간 Python import를 금지한다.

## 1. Phase 1 — 공유 DB에서 API 분리
- [Video](../../../backend/video/) 구조를 따라 `backend/live/`에 독립 FastAPI, 설정·DB·오류 처리, `requirements.txt`, `.env.example`, 테스트를 둔다.
- 기존 DB는 읽기 전용으로 조회하고 쓰기는 테스트 DB에서 검증한다. 사용자 JWT는 공유 시크릿으로 Live에서 독립 검증한다.
- `/api/live/broadcasts` 아래에 GET 목록·`/search`·`/{route_key}`, POST `/{route_key}/likes`, GET·POST·WS `/{route_key}/chat`을 제공한다.
- `/api/live/studio/*`에 방송 조회·세션 시작·수정·종료를 이관한다. 방송 생성 POST `/api/live/broadcasts`와 WS 채팅은 신규 구현한다.
- 목록은 `items`, 검색은 `next_after_id`를 유지한다. 방송 생성 시 `title`·`channel_id`·`category_id`를 받고 `route_key`는 `uuid4().hex`로 발급한다. 기존 경로는 유지한다.
- **AC-01** 단독 기동 후 `/health`, `/api/health`, `/api/live/health`와 API 계약·인증 테스트를 통과한다. 기존 P2P 시그널링은 복원하지 않는다.

## 2. Phase 2 — 논리 DB와 Kafka 분리
- `.162` PC의 MariaDB VM(`.169`)에 `enshora_live`만 생성한다. `backend/live/sql/001_schema.sql`에서 서비스 간 FK를 논리 ID로 바꾼다.
- `broadcasts`, `broadcast_tags`, `broadcast_products`, `broadcast_likes`, `chat_messages`, `studio_sessions`의 PK·경로 키를 보존하고 건수·체크섬을 대조한다.
- `KAFKA_BOOTSTRAP_SERVERS=192.168.0.180:9092`. `enshora-live-product-catalog-v1` 그룹으로 `enshora.catalog.product.v1`을 구독해 `product_catalog`를 갱신한다.
- 채널·카테고리는 이관 SQL로 갱신하고 채팅 표시명은 User `/api/me`에서 확인한다. 회원 원본은 CDC에서 제외하고 User 상품 상세의 방송 연결을 확인한다.
- [Live Kafka 계약](../../kafka/live.md)에 따라 `enshora-live-mariadb-source`에 고유 `database.server.id`, `ByLogicalTableRouter`, `key.enforce.uniqueness=false`를 적용한다.
- **AC-02** `(source_partition, source_offset)`으로 중복·역전을 방지하고 삭제·Tombstone은 `is_deleted=1`과 위치를 저장한다. 자동 커밋을 끄고 DB 커밋 성공 후에만 오프셋을 커밋한다.

## 3. 전용 VM 배포와 쓰기 전환
- 가이드의 Live 배포 위치를 변경한다. `.163` PC에 HAProxy(`.164`)와 Kafka(`.180`)를 유지하고 MediaMTX VM(`mediamtx-01`, `.173`, 초기 1 vCPU·RAM 4GB)을 추가한다.
- 신규 VM에서 Live API(`:8000`, 워커 1개), MediaMTX, 녹화 업로더를 독립 프로세스로 운영한다. VM 준비·미디어 단독 검증은 Phase 1과 병행한다.
- `infra/jenkins/live/Jenkinsfile`에 `live` 라벨, `enshora-live-env`, 배포 후 헬스 검사를 적용한다. `switch.sh`는 Live 미지원이므로 단일 VM에서 이전 릴리스로 복구한다.
- `infra/haproxy/haproxy.cfg`에서 `is_api` 앞에 `is_live`를 두고 검색 검증 전까지 `!legacy_search`로 `/api/live/broadcasts/search`를 User에 유지한다. 반영 전 `haproxy -c`로 검사한다.
- **AC-03** 기존 쓰기 중지 → 최종 차이 반영·대조 → 구·신규 쓰기 경로를 Live로 일원화한다. `scripts/crawlers/storage.py`의 `broadcast_products` 쓰기도 Live API로 전환한다.
- 외부에서 `/api/live/health`와 방송 조회가 200을 반환하고 `/api/health`가 계속 User로 연결되는지 확인한다. 송출은 후속 검증 후 공개한다.

## 4. 후속 작업 — 송출·녹화는 각각 별도 변경으로 진행
- 송출자는 WHIP으로 한 번 송출하고 시청자는 WHEP으로 수신한다. `infra/mediamtx/`와 프론트에서 송출 권한·HTTPS·ICE·UDP 8189 도달성을 검증한다.
- 송출 요청은 `idle`, 실제 수신 확인은 `publishing`, 종료 확정은 `ended`로 기록한다. 세션과 방송 시간은 한 트랜잭션으로 갱신하고 시청자 수와 상품 정보는 비동기로 반영한다.
- 녹화는 H.264·Opus의 fMP4 재생을 먼저 검증한다. 재인코딩 없이 완료된 조각을 순서대로 관리하고 MinIO 업로드 실패 시 재시도한다.
- [Video 계약](../../kafka/video.md)에 따라 전체 저장 확인 후 `POST /api/video/assets`로 `broadcast_id`를 연결해 다시보기를 한 번만 등록한다. API 재배포 중 영상 유지·녹화 재생·호스트 부하를 확인한다.

## 5. 검증과 복구
- `backend/`에서 `python -m ruff format --check user admin video live`, `python -m ruff check user admin video live`, `python -m pytest live/tests -q`, `python -m pytest user/tests -q`를 각각 실행한다.
- 크롤러·프론트·인프라 변경 시 [AGENTS.md](../../../AGENTS.md) 5장의 검증을 추가한다. 완료 후 [SPEC](../../../SPEC.md)과 [VM 배치](../../08-infra-hardware.md)를 갱신하고 `REVIEW.md`에 결과를 남긴다.
- 신규 DB 쓰기 전에는 기존 방송·스튜디오·검색 경로를 User로 복구하고 신규 경로를 닫는다. 쓰기 후에는 이전 Live 릴리스를 우선 복구하고, User 복귀는 쓰기 중지·역동기화 승인 및 대조 후 진행한다.
