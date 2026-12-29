# 015 — 사용자 화면 목업 제거 및 MSA 기준 데모 데이터 전환 리뷰

- **브랜치**: `feat/user-demo-data-cutover`
- **기준 계획**: [PLAN.md](PLAN.md)

## 1. 운영 반영 완료 항목 (미디어 · DB · CDC)
- **MinIO 적재**: `.20`의 다시보기 4종(`.mp4` · `.jpg`, 약 2.4GB)을 MinIO 2노드 클러스터(`enshora-media` 버킷 `replays/`, `live-loops/`)에 업로드하고 공개 읽기 정책 적용.
- **Nginx 프록시**: `nginx-01`(`.165`) · `nginx-02`(`.166`)에 `minio_media` 업스트림 및 `/media/replays/` · `/media/live-loops/` 프록시 적용 후 `https://enshora.kro.kr/media/{replays,live-loops,shorts}/...` **HTTP 206 Range 스트리밍** 확인.
- **Kafka v2 CDC 복구**: `mediamtx-01`(`.173`) `enshora-live-product-sync`의 구독 토픽을 `KAFKA_PRODUCT_TOPIC=enshora.catalog.product.v2`(`KAFKA_PRODUCT_GROUP_ID=enshora-live-product-catalog-v2`)로 전환해 `enshora_live.product_catalog` 동기화 확인.
- **MSA 기준 데모 데이터 적재**: `db-01` 백업(`/tmp/enshora_backup_20261229.sql`) 후 `enshora_user`(카테고리 9 · 채널 11 · 인기검색어 8 · 기본 상품 19), `enshora_live`(카탈로그 동기화 · 상시 라이브 3 · 다시보기 원본 4 · 상품 연결), `enshora_user`/`enshora_video` 방송 조회본, `enshora_video`(`video_assets` 다시보기 4 · SMB 실영상 쇼츠 12) 멱등 적재 완료.

## 2. 코드 변경 요약 (로컬 브랜치)
- `infra/nginx/sites-available/default`: 운영 `.165`/`.166` MinIO 프록시 설정 스냅샷 반영.
- `backend/video/asset/{repository.py,schemas.py}`, `tests/test_video_api.py`: `Asset` 응답에 `broadcast_route_key` 추가 및 단위 테스트 보완.
- `frontend/`: `demoBroadcasts.js`, `productDetail.js`, `tempShorts.js`, `useDemoProgress.js`, `useBroadcastTicker.js`, `storedLists.js`(`lo.cart`) 전면 삭제 및 `User` · `Live` · `Video` 실 API 전환(직접 진입·새로고침, 좋아요, 회원 장바구니·주문, 로딩/빈 상태/오류 UI).

## 3. 검증 결과
| 영역 | 명령 | 결과 |
| --- | --- | --- |
| 백엔드 포맷 | `python -m ruff format --check user admin video live` | ✅ 102 files formatted |
| 백엔드 린트 | `python -m ruff check user admin video live` | ✅ All checks passed |
| 백엔드 테스트 | `python -m pytest video/tests user/tests -q` | ✅ 62 passed |
| 프론트 테스트 | `npm run test` | ✅ 42 passed (0 failed) |
| 프론트 빌드 | `npm run build` | ✅ Built in 692ms |
| 운영 미디어·API | HTTPS Range + `/api/{categories,popular-keywords,products,live/broadcasts,video/clips,video/replays}` | ✅ 모두 200/206 확인 |

## 4. 남은 작업
- `feat/user-demo-data-cutover` 커밋·PR 병합 및 Jenkins 배포(`frontend` · `video`) 후 `egolite`(`test01`, `test02`)로 배포 화면 최종 회귀 검증.
- `enshora-user-broadcast-sync` · `enshora-video-broadcast-sync` 상시 systemd 워커 등록 및 관리자 화면 후속 점검.
