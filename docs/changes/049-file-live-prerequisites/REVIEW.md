# 파일 라이브 준비: 상품·방송 연결과 FFmpeg 접속 주소 — REVIEW

- 상태: ① 연결 API·썸네일, ② 관리자 상품 화면 운영 배포 완료([PR 310](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/310)) | ③ MediaMTX 설정은 진행 안 함

## 구현 결과
- `POST /api/live/broadcasts/{route_key}/products`를 추가했다. 관리자 로그인이 필요하고, 저장은 크롤러의 `link_products`를 함께 쓴다.
- 연결이 없는 방송은 순서를 `0`부터 매긴다. 크롤러 연결 API에도 적용된다.
- `POST /api/live/broadcasts`가 선택 항목 `thumbnail_url`을 받는다.
- 관리자 상품 화면은 저장 뒤 선택한 방송에 연결한다. Live 반영 전이면 1초 간격으로 최대 5번 시도하고, 실패하면 "방송 연결 다시 시도" 버튼을 보인다.

## 검증
- `ruff format --check`, `ruff check`: 통과
- pytest: user 30, admin 51, video 46, live 50개 통과(SQLite)
- 프론트엔드: `npm run test` 97개 통과, `npm run build` 통과
- 가짜 API 응답을 쓴 로컬 화면: 반영 지연 뒤 연결, 5번 실패 뒤 재시도, 방송을 고르지 않은 저장을 확인했다.

## 인수 조건
- AC-01: API 테스트와 로컬 화면으로 나누어 확인했다. 배포 후 관리자 화면에서 이어서 확인한다.
- AC-02: 비로그인·잘못된 토큰 거부, 중복 연결 방지를 테스트로 확인했다.
- AC-03: 배포 후 확인한다.
- AC-04·05: ③을 진행하지 않아 확인하지 않는다.

## 남은 일
- MariaDB와 실제 상품 CDC 지연에서는 확인하지 않았다.
- ③은 [090](../090-file-live-publish/REVIEW.md)으로 대체한다. 수집한 영상을 관리자 화면에서 바로 송출한다. FFmpeg로 자동 송출해야 할 때 다시 검토한다.
