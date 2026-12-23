# Enshora 프론트엔드

Vue 3와 Vue Router로 만든 단일 페이지 앱입니다. 진입점은 `index.html`과 `src/main.js`이고, 주소별 화면은 `src/router.js`에서 정합니다.

| 폴더 | 내용 |
| --- | --- |
| `src/pages/` | 주소별 화면과 공통 레이아웃 |
| `src/features/live/` | 방송, 상품, 장바구니, 스튜디오 |
| `src/features/chat/` | 실시간 채팅 |
| `src/features/auth/` | 로그인, 회원가입, 세션 |
| `src/shared/` | 여러 기능이 함께 쓰는 컴포넌트, 컴포저블, 유틸 |
| `src/styles/` | 전역 스타일 |

## 실행

`backend/`에서 API와 DB를 먼저 실행하고, 아래 명령을 `frontend/`에서 실행합니다.

```powershell
npm install
npm run dev
```

Vite의 `/api/*` 요청은 `http://127.0.0.1:8000`으로 전달됩니다. 기본 포트가 사용 중이면 Vite가 다음 포트를 안내합니다.

## 화면과 연동

| 주소 | 동작 | 연결 |
| --- | --- | --- |
| `/` | Enshora 홈. 상단 메뉴는 `/#live`, `/#clip` 구역으로 이동 | `GET /api/live/broadcasts`(10초마다). 나머지 콘텐츠는 예시 데이터 |
| `/search?q=검색어` | 상품·방송 검색 | `GET /api/products/search`, `GET /api/live/broadcasts/search` |
| `/products/{상품 번호}` | 상품 정보·재고 안내·연결 방송·장바구니 | `GET /api/products/{상품 번호}` |
| `/products/demo-{방송 번호}-{순번}` | 목업 방송 상품 상세 | 브라우저 목업 데이터 |
| `/live/{방송 번호}` | 방송 시청. 관리자가 켠 방송은 1번부터 번호를 받음 | WebSocket `/api/live/broadcasts/{id}/signaling`, `/chat` |
| `/live/115`~`/live/117` | 상시 라이브. 서버 시각에 맞춰 같은 장면을 반복 재생 | `GET /media/live-loops/{파일명}.mp4` |
| `/live/402`, `/live/413`~`/live/415` | 다시보기 영상 재생과 탐색 | `GET /media/replays/{파일명}.mp4` |
| `/login` | 로그인 | `POST /api/login`, 이후 `GET /api/me` |
| `/signup` | 회원가입 | `POST /api/signup` |

### 관리자 인증

같은 프론트엔드 빌드가 호스트에 따라 화면을 선택합니다. 일반 사용자는 `enshora.kro.kr`을 사용합니다.

| 관리자 주소 | 동작 | 연결 |
| --- | --- | --- |
| `https://admin.enshora.kro.kr/` | 세션과 관리자 권한을 확인하고 계정 화면 표시. 미인증 시 `/login`으로 이동 | `GET /api/admin/me` |
| `https://admin.enshora.kro.kr/studio` | 제목을 입력하고 새 라이브 송출 | `POST /api/live/broadcasts`, [WebRTC 테스트](../backend/docs/live-webrtc.md) |
| `https://admin.enshora.kro.kr/login` | 관리자 로그인 | `POST /api/admin` |
| `https://admin.enshora.kro.kr/signup` | 가입키로 첫 관리자 또는 추가 관리자 계정 생성. 성공하면 `/login`으로 이동 | `POST /api/admin/signup` |

로컬에서 관리자 화면을 보려면 `frontend/.env.local`에 `VITE_ADMIN_HOST=admin.localhost`를 설정하고
Vite를 다시 시작한 다음 `http://admin.localhost:5173/`을 엽니다. 이용자 화면은 `http://localhost:5173/`입니다.
송출하려면 백엔드의 `CORS_ALLOWED_ORIGINS`에도 `http://admin.localhost:5173`이 있어야 합니다.
가입키는 운영 담당자에게 받아 폼에 직접 입력합니다. 서버 설정은
[인증 API 문서](../backend/docs/auth.md)를 참고합니다.

검색과 상품 상세 화면의 상품 이름, 가격, 이미지는 `live_products` DB 응답을 그대로 표시합니다. 이미지 주소가 없거나 불러오지 못하면 연회색 배경 가운데에 Enshora 글자를 표시합니다.

상품 가격은 할인 없이 표시합니다. 쿠폰, 혜택, 예고, 팔로우, 방송 알림은 제공하지 않습니다. 방송 번호·제목과 방송 화면의 상품은 `src/features/live/data/demoBroadcasts.js`의 목업이며 DB의 방송·상품과 연결되어 있지 않습니다. 관리자 업로드와 운영 Nginx의 다시보기 영상 제공은 구현하지 않았습니다.

### 다시보기 영상 (로컬)

영상은 용량이 커서 저장소와 빌드 결과에 넣지 않습니다. MP4를 팀에서 따로 받아 한 폴더에 두고, `frontend/.env`에 폴더의 절대 경로를 적은 뒤 개발 서버를 재시작합니다.

```dotenv
REPLAY_MEDIA_DIR=C:/path/to/replays
```

`npm run dev`와 `npm run preview`가 이 폴더의 `.mp4`와 `.jpg`를 `/media/replays/`로 제공합니다. 파일명은 `src/features/live/data/demoBroadcasts.js`의 `video`, `cover` 값과 같아야 합니다. 영상이 없으면 표지와 안내 문구를, 표지가 없으면 이모지 화면을 표시합니다.

### 상시 라이브 영상

상시 라이브 3개는 다시보기와 분리한 폴더의 영상을 사용합니다. 로컬에서는 `LIVE_LOOP_MEDIA_DIR`에 폴더를 지정하고, 운영에서는 두 Nginx 서버가 모두 `/media/live-loops/`를 제공해야 합니다. 영상을 교체할 때는 새 파일명으로 올리고 `demoBroadcasts.js`의 주소를 바꿉니다.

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

`public/`의 `login.html`, `signup.html`, `studio.html`은 예전 주소를 새 주소로 보내는 파일입니다. 배포할 때 서버의 기존 파일을 지우지 않으므로, 예전 화면이 계속 열리지 않도록 덮어씁니다.
