# 03. 쇼츠 미디어 수집·메타데이터·서빙 구성 정리

> 대용량 미디어 파일(`.mp4`, `.jpg`)은 `AGENTS.md` 규칙에 따라 Git에 커밋하지 않고 별도 스토리지(Google Drive / 서버 SMB 공유 / MinIO)에 보관합니다. 이 문서는 수집·구축한 쇼츠 데이터셋 현황, Nginx SMB 서빙 아키텍처, 그리고 현행 `backend/video/` API 연동 기준을 정리합니다.

## 1. 수집 현황 요약 (`2026-12-24` 기준)

- **출처**: Pixabay Video API (`video_type=film`, `order=popular`, `safesearch=true`)
- **총 수집 수량**: **4,394개** (1차 `1,199개` + 2차 확장 `3,195개`, 중복 ID 제외)
- **총 용량**:
  - 원본(`raw/*.mp4`): **116.83 GiB** (Google Drive 보관)
  - 편집본(`shorts/*.mp4`): **79.19 GiB** (서버 SMB 공유 + 작업 노트북 보관)
  - 썸네일(`shorts/*.jpg`): **4,394장** (각 편집본의 첫 프레임 추출)
- **영상 속성**:
  - `9:16` 크롭 인코딩 적용: `4,082개` / `9:16` 허용 오차(`±0.015`) 이내라 스트림 복사(`-c copy`): `312개`
  - 오디오 트랙 포함: `1,571개` / 무음: `2,823개`
- **한국어 메타데이터**: 전체 **4,394개** 항목에 대해 `title`, `description`, `product_name`, `product_price`, `product_stock`, `product_emoji`, `notice` 작성 및 검증 완료 (`MISSING=0`, `EMPTY=0`, `BAD=0`; `channel_name`은 채널 제거 이후 필수 항목 아님)

### 카테고리별 분포 (15개 카테고리)

| 카테고리 슬러그 | 한국어 카테고리 | 수량 |
|---|---|---:|
| `fruits` | 과일·청과 | 500 |
| `rice_meal` | 밥·볶음·밀키트 | 479 |
| `icecream_snack` | 아이스크림·간식 | 466 |
| `healthy_nuts` | 견과·건강식품 | 434 |
| `vegetables` | 채소·샐러드 | 374 |
| `kitchen_prep` | 식재료·조리 | 351 |
| `dairy_cheese` | 치즈·유제품·꿀 | 292 |
| `pork_chicken` | 닭·돼지고기 | 286 |
| `coffee_tea` | 커피·차·음료 | 269 |
| `seafood` | 수산물·해산물 | 267 |
| `bakery_dessert` | 베이커리·디저트 | 184 |
| `korean_asian` | 한식·아시안 | 170 |
| `beef_steak` | 소고기·스테이크 | 150 |
| `eggs_breakfast` | 달걀·브런치 | 92 |
| `noodles_soup` | 면·국물·요리 | 80 |
| **합계** | | **4,394** |

## 2. 수집·전처리 파이프라인

1. **원본 수집**: 카테고리별 영문 검색어(최대 10개 쿼리 × 최대 5페이지, `per_page=100`)로 Pixabay Video API를 조회해 `large`(60 MB 초과 시 `medium` 폴백) 스트림을 임시 폴더로 다운로드합니다.
2. **편집본(`9:16`) 및 썸네일 생성 (`ffmpeg`)**:
   - 이미 `9:16`(허용 오차 `±0.015`)인 영상은 화질 손실 없이 `-c copy -movflags +faststart`로 처리합니다.
   - 가로 영상 등은 중앙 기준 `9:16` 크롭(`crop`), `libx264 -crf 16 -preset medium -pix_fmt yuv420p`, 오디오 스트림 복사(`-c:a copy`, 실패 시 `aac 192k` 폴백), `+faststart` 옵션을 적용합니다.
   - 썸네일은 편집본의 첫 프레임(`select=eq(n\,0)`, `-q:v 2`)으로 `.jpg`를 생성합니다.
3. **하이브리드 보관 정책**:
   - **원본(`raw/*.mp4`)**: Google Drive `raw` 폴더로 업로드한 뒤 로컬 임시 원본을 즉시 삭제해 작업 노트북 디스크를 절약합니다.
   - **편집본(`shorts/*.mp4`, `*.jpg`)**: 로컬 폴더에 저장하고, 별도 증분 동기화 데몬이 `.part` → `rename` 원자적 SFTP 업로드로 서버 호스트에 실시간 반영합니다.
4. **메타데이터 보강**: 신규 수집 항목은 `pixabay_id` 기준으로 샤드 분할 후 한국어 홈쇼핑 문구를 생성해 `manifest.json`에 병합·검증합니다(`channel_name`은 병합 입력·검증에 필요하지 않음).

## 3. 저장 및 서빙 아키텍처

```text
[작업 노트북] ──(원본 raw/*.mp4)──▶ [Google Drive]
      │
      └──(편집본 .mp4/.jpg, 원자적 SFTP)──▶ [호스트 192.168.0.162: C:\media\shorts\pixabay]
                                                       │ (Windows SMB 3.0 읽기 전용 공유)
                                          ┌────────────┴────────────┐
                                          ▼                         ▼
                             [nginx-01 (192.168.0.165)] [nginx-02 (192.168.0.166)]
                               /srv/media/shorts (ro)     /srv/media/shorts (ro)
                               + MinIO 프록시(/replays, /live-loops)
                                          └────────────┬────────────┘
                                                       ▼
                                          [HAProxy (192.168.0.164)]
                                                       ▼
                                            https://enshora.kro.kr

[fastapi-01 (.167) / fastapi-02 (.168) :8200 — backend/video]
  enshora_video.video_assets ──▶ GET /api/video/clips, GET /api/video/replays
```

### 중복 제거: Windows SMB 3.0 단일 공유 채택 배경

초기에는 `nginx-01`(Blue)과 `nginx-02`(Green) VM 내부에 편집본을 각각 복제했으나, 두 VM이 같은 물리 호스트(`192.168.0.162`, 256 GB SSD)에 있어 용량이 2배로 소모되는 문제가 있었습니다. 동일 호스트 내 두 가지 공유 방식을 실측 비교한 결과 **Windows SMB 3.0 (`cifs`)**를 채택했습니다.

| 비교 항목 | Windows SMB 3.0 (`cifs`) | VMware 공유 폴더 (`vmhgfs-fuse`) |
|---|---|---|
| 50 MB 콜드 읽기 (`nginx-01` / `02`) | **83.96 / 88.67 MB/s** | 2.59 / 2.59 MB/s (약 19초 지연) |
| Nginx 10.66 MB MP4 콜드 서빙 | **47.24 MB/s** (`0.226s`) | 0.56 MB/s (`19.158s`) |
| Nginx 동시 10×2 MB Range 서빙 | **172.94 MB/s** (`10/10`) | 97.51 MB/s (`10/10`) |

- **SMB 마운트 설정**: 두 Nginx VM의 `/etc/fstab`에 `ro,vers=3.0,credentials=/etc/smb-shorts.cred,uid=www-data,gid=www-data,file_mode=0444,dir_mode=0555,_netdev,nofail,x-systemd.automount`로 영구 등록했습니다. (인증 파일은 `root:root`, `chmod 600`으로 관리하며 저장소에 커밋하지 않습니다.)
- **Nginx 설정**: [infra/nginx/sites-available/default](../infra/nginx/sites-available/default)의 `location ^~ /media/shorts/` 블록에서 `root /srv; try_files $uri =404;`와 함께 SMB 안정성을 위해 `sendfile off;`를 적용했습니다. 다시보기(`/media/replays/`)와 상시 라이브(`/media/live-loops/`)는 MinIO 2노드 클러스터로 프록시합니다.
- **VMDK 용량 회수**: 중복 파일 제거 후 두 Nginx VM에서 `vmware-toolbox-cmd disk shrink /`를 무중단 실행해 VMDK 실사용 크기를 `27.91 / 28.04 GB` → **`8.62 / 8.59 GB`**로 축소했습니다(호스트 여유 공간 약 38.7 GB 회수).

## 4. 백엔드(`video`) · 프론트엔드 연동

과거 임시 `GET /api/temp/shorts` (`manifest.json` 직접 읽기) 방식은 종료되었으며, 현재는 독립 **`backend/video/` (`:8200`)** 서비스가 `enshora_video.video_assets` 테이블을 기반으로 쇼츠와 다시보기 메타데이터를 제공합니다([backend/video/asset/router.py](../backend/video/asset/router.py)).

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| `GET` | `/api/video/clips` | 숏클립 목록 조회 (`after_id`, `limit`, `category_id`, `q`, `shuffle`, `live_first_limit`) |
| `GET` | `/api/video/clips/{route_key}` | 숏클립 단건 상세 조회 |
| `GET` | `/api/video/replays` | 다시보기 목록 조회 (`after_id`, `limit`, `category_id`, `q`) |
| `GET` | `/api/video/replays/{route_key}` | 다시보기 단건 상세 조회 |
| `GET` | `/api/video/assets/{asset_id}` | 영상 자산 ID 단건 조회 |
| `POST` | `/api/video/assets` | 영상 자산 등록 (종료 방송 녹화 업로더 등에서 호출) |

- **방송 정보 동기화**: `enshora_video.broadcast_catalog`는 Kafka 워커(`enshora-video-broadcast-catalog-v1`, [backend/video/sync/broadcast_catalog.py](../backend/video/sync/broadcast_catalog.py))가 `enshora.live.broadcast.v1`을 구독해 갱신합니다.
- **프론트엔드 연동**: 이용자 홈 및 `/shorts/{routeKey}`·`/replays/{routeKey}`는 [frontend/src/features/live/api/videoAssets.js](../frontend/src/features/live/api/videoAssets.js)를, 관리자 `/shorts`·`/replays` 화면은 [frontend/src/features/admin/api/console.js](../frontend/src/features/admin/api/console.js)를 통해 위 API를 호출하며, 영상 바이너리는 응답의 `video_url`(`https://enshora.kro.kr/media/shorts/...` 또는 `/media/replays/...`)로 재생합니다.

## 5. 데이터 백업 위치 및 추가 수집 시 참고

- **Google Drive 백업**: 팀 공용 드라이브 `mlo-03-p3-team2/videos/pixabay/`
  - `raw/`: 원본 `.mp4` (4,394개)
  - `manifest.json` / `manifest.csv`: 최신 메타데이터 백업
- **서버 호스트 (`192.168.0.162`)**:
  - 편집본 경로: `C:\media\shorts\pixabay` (`4,394`쌍, 호스트 `C:` 여유 `50.95 GB`)
  - 추후 추가 적재 시 호스트 여유 공간 안전 하한(`15 GB`)을 유지하는 것을 권장합니다.
- **추가 수집 시 주의사항**:
  - 기존 `manifest.json`의 `pixabay_id` 목록을 기준으로 중복을 자동 스킵하므로 이전 지점부터 이어서 수집할 수 있습니다.
  - `ffmpeg` 다중 워커 실행 시 CPU 점유가 높아질 수 있으므로, 작업 병행 시 `--workers 1 --ffmpeg-threads 4` 등 저부하 옵션을 권장합니다.
  - 신규 영상 파일을 `192.168.0.162`에 먼저 적재한 뒤, 한국어 메타데이터 병합·검증을 마치고 `enshora_video.video_assets`에 등록해야 라이브에 정상 노출됩니다.
- **관련 수집·운영 스크립트 (`scripts/shorts/`)**:
  - [scripts/shorts/fetch_pixabay_shorts.py](../scripts/shorts/fetch_pixabay_shorts.py): Pixabay 수집 → `9:16` 편집본·썸네일 생성 → (선택) Google Drive 원본 업로드 및 `manifest.json` 누적 (`PIXABAY_API_KEY` 환경변수 필요)
  - [scripts/shorts/sync_shorts_sftp.py](../scripts/shorts/sync_shorts_sftp.py): 로컬 편집본을 미디어 호스트로 원자적 SFTP 증분 동기화 (`SHORTS_HOST_IP`, `SHORTS_HOST_USER`, `SHORTS_HOST_PASSWORD` 환경변수 또는 CLI 인자)
  - [scripts/shorts/merge_manifest_shards.py](../scripts/shorts/merge_manifest_shards.py): 한국어 메타데이터 샤드(`output_*.json`)를 `manifest.json`에 병합하고 필수 필드 검증
- **알려진 보류 이슈**:
  - 고비트레이트 4K 쇼츠 버퍼링 이슈: GitHub Issue `#89` (보류)
  - Nginx 동시 접속/FD 부하 측정 기록: GitHub Issue `#91` (보류)
