# Enshora 프론트엔드

Vue 3와 Vue Router로 만든 단일 페이지 앱입니다. 진입점은 `index.html`과 `src/main.js`이고, 주소별 화면은 `src/router.js`에서 정합니다.

| 폴더 | 내용 |
| --- | --- |
| `src/pages/` | 주소별 화면과 공통 레이아웃 |
| `src/features/admin/` | 관리자 콘솔 API·대시보드·파이프라인·통계 |
| `src/features/live/` | 방송, 상품, 장바구니, 주문, 숏클립·다시보기, 스튜디오 |
| `src/features/chat/` | 실시간 채팅 |
| `src/features/auth/` | 로그인, 회원가입, 세션 |
| `src/shared/` | 여러 기능이 함께 쓰는 컴포넌트, 컴포저블, 유틸 |
| `src/styles/` | 전역 스타일 |
| `DESIGN.md` | OpenDesign 기준 디자인 시스템 명세서 ([한글판](../docs/04-design-system.md)) |

## 실행

`backend/`에서 API와 DB를 먼저 실행하고, 아래 명령을 `frontend/`에서 실행합니다.

```powershell
npm install
npm run dev
```

> **로컬 4서비스 프록시 참고**: 현재 [vite.config.js](vite.config.js)는 모든 `/api/*` 요청을 `http://127.0.0.1:8000`(`user`)으로만 전달합니다. 로컬에서 `admin(:8100)`·`video(:8200)`·`live(:8001)`를 동시에 연동해 확인하려면 로컬 리버스 프록시(HAProxy/Nginx)를 두거나, 작업 대상 서비스에 맞춰 `VITE_API_BASE_URL` 또는 Vite 프록시를 조정해 사용합니다.

## 화면과 연동

| 주소 | 동작 | 연결 |
| --- | --- | --- |
| `/` | Enshora 홈 (라이브·숏클립·다시보기·카테고리·인기 검색어) | `GET /api/live/broadcasts`, `GET /api/video/clips`, `GET /api/video/replays`, `GET /api/categories`, `GET /api/popular-keywords` |
| `/search?q=검색어` | 상품·방송 검색 | `GET /api/products/search`, `GET /api/live/broadcasts/search` |
| `/products/{상품 번호}` | 상품 정보·재고 안내·연결 방송·회원 장바구니 | `GET /api/products/{상품 번호}`, `/api/cart*` |
| `/orders` | 회원 주문 조회·취소·환불 | `GET /api/orders`, `POST /api/orders/{order_id}/cancellations`, `POST /api/orders/{order_id}/refunds` |
| `/live/{방송 키}` | 라이브 시청, 실시간 채팅·공지, 좋아요, 장바구니 | WHEP `/media/{방송 키}/whep`, `GET /api/live/broadcasts/{방송 키}`, WS `/api/live/broadcasts/{방송 키}/chat` |
| `/shorts/{영상 키}` | 숏클립 재생 | `GET /api/video/clips/{영상 키}`, `/media/shorts/*` |
| `/replays/{영상 키}` | 다시보기 재생 | `GET /api/video/replays/{영상 키}`, `POST /api/video/replays/{영상 키}/views`, `/media/replays/*` |
| `/login` | 로그인 | `POST /api/login`, 이후 `GET /api/me` |
| `/signup` | 회원가입 | `POST /api/signup` |

장바구니에서 `POST /api/orders/test-payments`로 테스트 결제합니다. 배송비와 주문 상태별 처리는 [주문 연동 가이드](../docs/07-user-api-frontend-handoff.md)를 참고하세요.

### 관리자 콘솔 (`admin.enshora.kro.kr`)

같은 프론트엔드 빌드가 호스트에 따라 화면을 선택합니다. 일반 사용자는 `enshora.kro.kr`을 사용합니다.

| 관리자 주소 | 동작 | 연결 |
| --- | --- | --- |
| `/` | 관리자 홈·실시간 대시보드·방송 목록·생성 | `GET /api/admin/me`, `GET /api/admin/dashboard`, `GET/POST /api/live/broadcasts` |
| `/broadcasts/{방송 키}` | 방송 상품 연결·해제·대표 상품 지정, 스튜디오 송출(WHIP)·실시간 채팅·공지 | `/api/live/broadcasts/{방송 키}*`, `/api/live/studio/*`, `/media/{방송 키}/whip` |
| `/shorts`, `/replays` | 숏클립·다시보기 목록 조회 및 미리보기 | `GET /api/video/clips`, `GET /api/video/replays` |
| `/products` | 상품 목록 조회 및 신규 등록 | `GET /api/admin/products`, `POST /api/products` |
| `/pipeline` | 데이터 처리 흐름, 저장 공간, HDFS·YARN·Spark 상태 | `GET /api/admin/pipeline/overview`, `GET /api/admin/pipeline/status` |
| `/analytics` | 핵심 지표, 일별 결제금액 및 방송별 집계 | `GET /api/admin/analytics/results`, `GET /api/admin/broadcasts` |
| `/ml` | 학습 데이터 준비 상태·채팅 감성 분석 | `GET /api/admin/analytics/results` |
| `/security` | 패시브 IDS 탐지·분석 | `GET /api/admin/security/overview` |
| `/login` | 관리자 로그인 | `POST /api/admin` |
| `/signup` | 가입키로 관리자 계정 생성 (성공 시 `/login` 이동) | `POST /api/admin/signup` |

로컬에서 관리자 화면을 보려면 `frontend/.env.local`에 `VITE_ADMIN_HOST=admin.localhost`를 설정하고
Vite를 다시 시작한 다음 `http://admin.localhost:5173/`을 엽니다. 이용자 화면은 `http://localhost:5173/`입니다.
가입키는 운영 담당자에게 받아 폼에 직접 입력합니다. 백엔드 실행과 환경변수 설정은
[백엔드 안내](../backend/README.md)를 참고합니다.

검색과 상품 상세 화면의 상품 이름, 가격, 이미지는 `enshora_user` DB 기반 User 상품 API 응답을 그대로 표시합니다. 이미지 주소가 없거나 불러오지 못하면 연회색 배경 가운데에 Enshora 글자를 표시합니다. 채널·팔로우·쿠폰·방송 알림은 제공하지 않으며, 과거 브라우저 목업(`demoBroadcasts.js` 등)은 `015-user-demo-data-cutover`에서 제거되었습니다.

### 다시보기 · 상시 라이브 영상 (로컬 개발)

영상은 용량이 커서 저장소에 넣지 않습니다. 운영 환경에서는 Nginx가 MinIO(`/media/replays/`, `/media/live-loops/`)와 SMB(`/media/shorts/`)로 서빙합니다. 로컬 개발 서버에서 미디어 파일을 직접 서빙해야 하면 `frontend/.env`에 폴더 경로를 지정합니다.

```dotenv
REPLAY_MEDIA_DIR=C:/path/to/replays
LIVE_LOOP_MEDIA_DIR=C:/path/to/live-loops
```

`npm run dev`와 `npm run preview`가 지정 폴더의 `.mp4`와 `.jpg`를 `/media/replays/`, `/media/live-loops/`로 제공합니다.

### 영상 준비

새 영상은 H.264/AAC로 준비하고, 재생 정보(`moov`)를 파일 앞에 둡니다.

```powershell
ffmpeg -i input.mp4 -c copy -movflags +faststart output.mp4
```

표지는 영상의 한 장면을 같은 이름의 JPG로 저장합니다. `-ss`는 장면의 위치(초)입니다.

```powershell
ffmpeg -ss 60 -i output.mp4 -frames:v 1 -q:v 3 output.jpg
```

## 빌드 확인

```powershell
npm ci
npm run test
npm run build
```

Jenkins 프론트엔드 잡은 같은 `npm ci`와 `npm run build`를 실행하고, 생성된 `dist/`만 Nginx로 배포합니다. 프론트엔드 빌드에는 Python `requirements.txt`를 사용하지 않습니다.

화면 주소는 브라우저에서 처리하므로 운영 Nginx는 파일이 없는 경로에 `index.html`을 반환해야 합니다.
기존 `/api/` 프록시는 그대로 사용합니다.
두 운영 호스트에서 같은 프론트엔드 슬롯의 빌드 파일을 제공하고
`admin.enshora.kro.kr`의 `/`, `/login`, `/signup`에도 아래 SPA 처리를 적용합니다.
관리자 호스트의 `/api/`는 기존 FastAPI 프록시를 사용합니다.

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

`public/`의 `login.html`, `signup.html`은 예전 주소를 새 주소로 보내는 파일입니다. 배포할 때 서버의 기존 파일을 지우지 않으므로, 예전 화면이 계속 열리지 않도록 덮어씁니다.
