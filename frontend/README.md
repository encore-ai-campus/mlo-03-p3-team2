# Enshora 프론트엔드

Vite 기반 HTML·CSS·JavaScript 화면입니다. 홈과 방송 시청은 `index.html`이 담당하고, 송출 스튜디오(`studio.html`)만 Vue를 사용합니다.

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
| `/` | Enshora 홈 | 상품 목록 `GET /api/products`; 라이브 템플릿 콘텐츠는 예시 데이터 |
| `/search?q=검색어` | 상품·방송 검색 | `GET /api/products/search`, `GET /api/live/broadcasts/search` |
| `/live/{방송 번호}` | 방송 시청. LIVE(101~114)는 실시간 영상과 채팅 연결 | WebSocket `/api/live/broadcasts/{id}/signaling`, `/chat` |
| `/live/402`, `/live/413`~`/live/415` | 다시보기 영상 재생과 탐색 | `GET /media/replays/{파일명}.mp4` |
| `/studio`, `/studio/{방송 번호}` | 송출할 LIVE 방송 선택과 송출. `studio.html`로 이동 | [WebRTC 테스트](../backend/docs/live-webrtc.md) |
| `/login.html` | 로그인 | `POST /api/login`, 이후 `GET /api/me` |
| `/signup.html` | 회원가입 | `POST /api/signup` |

상품 이름과 가격은 `live_products` DB 응답을 그대로 표시합니다. 데모 사진은 화면에서 `product_key`에 따라 로컬 이미지로 연결하며 DB의 실제 상품 이미지로 취급하지 않습니다. 이미지 파일과 Pixabay 출처·라이선스 기록은 `src/features/live/assets/product-demo/`에 있습니다.

라이브·숏클립·예고·혜택 메뉴는 제거했습니다. 방송 번호·제목과 방송 화면의 상품은 `src/features/live/data/demoBroadcasts.js`의 목업이며 DB의 방송·상품과 연결되어 있지 않습니다. 관리자 업로드와 운영 Nginx의 다시보기 영상 제공은 구현하지 않았습니다.

### 다시보기 영상 (로컬)

영상은 용량이 커서 저장소와 빌드 결과에 넣지 않습니다. MP4를 팀에서 따로 받아 한 폴더에 두고, `frontend/.env`에 폴더의 절대 경로를 적은 뒤 개발 서버를 재시작합니다.

```dotenv
REPLAY_MEDIA_DIR=C:/path/to/replays
```

`npm run dev`와 `npm run preview`가 이 폴더의 `.mp4`와 `.jpg`를 `/media/replays/`로 제공합니다. 파일명은 `src/features/live/data/demoBroadcasts.js`의 `video`, `cover` 값과 같아야 합니다. 영상이 없으면 표지와 안내 문구를, 표지가 없으면 이모지 화면을 표시합니다.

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

Vite 개발 서버는 `/search`로 직접 접속하면 메인 HTML을 반환합니다. 운영 Nginx에서도
주소 직접 접속과 새로고침을 지원하려면 프론트엔드 서버 블록에 아래 경로를 설정합니다.
기존 `/api/` 프록시는 그대로 사용합니다.

```nginx
location = /search {
    try_files /index.html =404;
}
```
