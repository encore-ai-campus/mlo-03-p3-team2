# 라이브온 프론트엔드 데모

강사님이 제공한 HTML·CSS·JavaScript 목업을 홈과 방송 목록으로 사용합니다. 로그인과
회원가입 화면은 같은 스타일로 추가했습니다.

## 실행

```bash
npm install
npm run dev
```

개발 서버 주소의 `/`에서 라이브온 홈이 열립니다. 제공 코드의 자체 화면 경로는 `#/home`,
`#/live`, `#/clip`, `#/schedule`, `#/benefit`, `#/search`입니다.

Enshora 사용자 쇼핑 흐름 데모는 개발 서버 주소 뒤에 `/enshora/`를 붙여 열 수 있습니다.
HTML·CSS·JavaScript와 사진 파일은 `public/enshora/`에 있습니다. 방송 목록, 상품 상세,
채팅 입력, 연결 상태 선택은 화면 시연용이며 실제 영상·채팅·결제 서버와 연결되지 않습니다.

팀 공유 화면 폴더에서도 같은 데모를 `/liveon/enshora/` 경로로 열 수 있습니다.
복사본은 `public/liveon/enshora/`에 두었으며 기존 `public/liveon/` 화면은 유지했습니다.

## 화면·API 경로 매핑

| 브라우저 주소 | 화면 동작 | API 요청 |
| --- | --- | --- |
| `/` | 라이브온 홈 | 초기 목록은 목업 데이터라 API 요청 없음 |
| `/#/home`, `/#/live`, `/#/clip`, `/#/schedule`, `/#/benefit` | 홈·라이브·숏클립·예고·혜택 화면 | 목업 데이터라 API 요청 없음 |
| `/#/search?q=검색어` | 검색 결과 화면 | 현재는 `app.js`의 목업 데이터를 브라우저에서 검색하며 API 요청 없음 |
| `/login.html` | 로그인 | `POST /api/login` (`login_id`, `password`) |
| `/signup.html` | 회원가입 | `POST /api/signup` (`login_id`, `email`, `password`) |

백엔드에는 `GET /api/products/search?q=검색어&after_id=0&limit=20` 상품 검색 API가
있지만, 현재 목업 검색 화면과 연결되어 있지 않습니다. 프론트 개발 서버는 `/api/*` 요청을
`http://127.0.0.1:8000`으로 전달하므로 실제 인증과 API 검색을 사용하려면 백엔드와 DB를
실행해야 합니다.

방송, 상품, 채팅은 제공 코드의 공용 목업 데이터입니다. 사용자별 방송 목록과 실시간
영상·채팅 연동은 포함되어 있지 않습니다.
