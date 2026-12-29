# 015 — 사용자 화면 목업 제거 및 MSA 기준 데모 데이터 전환

- **등급**: `R3` (운영 DB 기준 데이터 적재 · Kafka v2 CDC 동기화 · 프론트엔드 전면 실 API 전환)
- **담당**: 조경호 (`backend/video/`, `infra/`, DB/CDC/MinIO 전환) · 공유 대상: 이자연(`frontend/`), 전희정(`backend/user/`), 이세훈(`backend/live/`)
- **목표**: `enshora.kro.kr` 사용자 화면에서 하드코딩 목업(`demoBroadcasts.js`, `lo.cart`, `demo-*`, `/temp/shorts`)을 전면 제거하고, `User` · `Live` · `Video` API와 MinIO/SMB 실미디어를 직접 서비스한다. (관리자 화면 후속 정리는 별도 변경으로 분리)

## 1. 배경 및 실사 결과
- 배포 환경 점검(`egolite`) 결과 홈·플레이어·장바구니 일부가 `demoBroadcasts.js` 목업에 의존하고 `/api/temp/shorts`가 404를 반환했다.
- 실서버 실사 결과 `enshora-live-product-sync`가 기본 `v1` 토픽을 구독해 `v2` 상품이 누락됐고, 다시보기 MP4는 `.20` 호스트에, 숏클립 4,395쌍은 SMB(`/srv/media/shorts/pixabay`)에 존재했다.

## 2. 변경 범위 및 계약
1. **미디어 및 Nginx (`infra/nginx/sites-available/default`)**
   - `.20`의 다시보기 4종(`.mp4`·`.jpg`)을 MinIO 2노드 클러스터(`enshora-media` 버킷 `replays/`, `live-loops/`)에 적재하고, Nginx `.165`/`.166`이 `/media/replays/` · `/media/live-loops/`를 MinIO로 프록시(HTTP 206 Range 지원)한다.
2. **MSA 기준 데모 데이터 적재 및 CDC 정합성**
   - `enshora-live-product-sync`의 구독 토픽을 `enshora.catalog.product.v2`로 전환한다.
   - `enshora_user`(카테고리 9 · 채널 · 인기검색어 8 · 기본 상품 19) → `enshora_live`(카탈로그 동기화 · 상시 라이브 3 · 다시보기 원본 4 · 상품 연결) → `enshora_user`/`enshora_video` 방송 조회본 동기화 → `enshora_video`(`video_assets` 다시보기 4 · 쇼츠 12) 순으로 멱등 적재한다.
3. **Video API 최소 보완 (`backend/video/`)**
   - `Asset` 응답에 `broadcast_route_key`를 추가해 숏클립·다시보기 플레이어가 연결된 Live 방송의 상품·좋아요 API를 바로 조회할 수 있게 한다.
4. **프론트엔드 목업 제거 (`frontend/`)**
   - `demoBroadcasts.js`, `productDetail.js`, `tempShorts.js`, `useDemoProgress.js`, `useBroadcastTicker.js`, `lo.cart`를 제거한다.
   - 홈(카테고리·인기검색어·라이브·숏클립·다시보기), 검색, 상품 상세, 라이브/클립/다시보기 플레이어(직접 진입·새로고침 포함), 좋아요, 회원 장바구니·주문을 실 API로 단일화하고 로딩·빈 상태·오류 상태를 명확히 구분한다.

## 3. 호환성 및 롤백 절차
- **DB 백업**: 적재 전 `db-01`에 `mysqldump` 백업(`/tmp/enshora_backup_20261229.sql`)을 보관했으며, 기존 회원(`test01`, `test02`, `admin01`)과 기존 레코드를 유지한 채 `ON DUPLICATE KEY UPDATE`로 멱등 적재한다.
- **롤백**: 프론트엔드/백엔드는 HAProxy Blue/Green 슬롯 전환(`switch.sh`)으로 즉시 복구하고, Nginx는 `default.bak`으로, DB는 백업 덤프로 복구한다.

## 4. 검증 계획
- `backend/`: `ruff format --check`, `ruff check`, `pytest video/tests user/tests -q`
- `frontend/`: `npm run test`, `npm run build`
- 배포 후 `egolite`로 `test01` · `test02` 로그인 → 홈(라이브/숏클립/다시보기 실영상 재생) → 검색 → 상품 상세 → 장바구니·주문 → 라이브 좋아요·채팅 회귀 확인
