# Enshora 메인·인증·검색 연동

## 화면 범위

메인 디자인 기준은 `liveon.zip` 홈 템플릿입니다. 서비스 진입점은 `frontend/index.html`이며 로그인, 회원가입, 송출 스튜디오는 별도 HTML 화면으로 연결했습니다.

| 화면 | 경로 | 연동 |
| --- | --- | --- |
| 메인 | `/` | 상품 목록 `GET /api/products`; 방송·클립 등의 홈 미리보기는 정적 템플릿 데이터 |
| 상품·방송 검색 | `/search?q=검색어` | `GET /api/products/search`, `GET /api/live/broadcasts/search` |
| 로그인 | `/login.html` | `POST /api/login`, 홈 진입 시 `GET /api/me` |
| 회원가입 | `/signup.html` | `POST /api/signup` |

기존 Vue 목업 화면, 이전 Enshora 화면 `frontend/public/enshora/`, 중복 경로 `frontend/public/liveon/enshora/`와 `frontend/public/liveon/index.html`을 제거했습니다. 라이브·숏클립·예고·혜택은 별도 메뉴로 연결하지 않습니다. 방송 카드는 `/live/{방송 번호}` 시청 화면으로 이동하고, 송출은 `/studio`에서 합니다. 이 화면의 코드는 `frontend/src/`에 있습니다.

## DB와 데모 이미지

상품 이름과 가격은 `live_products` 테이블을 API로 조회합니다. 카드 사진은 DB 이미지가 아니라 `product_key`를 기준으로 프론트에서 선택하는 시연용 이미지입니다. 정적 파일은 `frontend/src/features/live/assets/product-demo/`에 있고 출처 기록은 `credits.json`에 있습니다. 실제 상품 이미지 관리 기능은 포함하지 않습니다.

상품 목록·검색 API는 `items`와 `next_after_id` 페이지 응답을 사용합니다. 상품 테이블과 시연 상품은 Alembic 마이그레이션으로 준비합니다. 사용자 테이블은 `backend/migrations/20261218_create_users.sql` DDL로 준비합니다.

## 범위 밖

방송 DB 연동과 검색, 관리자 영상 업로드, Nginx 영상 저장은 후속 작업입니다. 홈의 라이브 영역은 디자인 템플릿 미리보기이며 DB 연동된 방송 목록으로 표시하면 안 됩니다.
