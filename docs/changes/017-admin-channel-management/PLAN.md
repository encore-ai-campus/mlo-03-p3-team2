# 관리자 채널(상점) 관리 — PLAN

- 위험도: R3 | 담당: 이자연 | 상태: **취소 · 코드 제거 완료(2026-12-29)**

> 담당자 결정으로 채널 관리 화면을 두지 않습니다. 아래 내용은 취소 전 계획 기록이며 현재 코드에는 없습니다. 제거 범위와 남은 확인은 [REVIEW.md](REVIEW.md)를 봅니다.

## 1. 목적과 범위
- 목적: 관리자 화면에서 채널(상점)을 조회·추가·수정하고, 기존 User API의 상품·방송 채널 선택에 반영한다.
- 범위: 상점 이름, 소개글, 프로필 이모지·이미지, 배너 이미지를 관리한다. 연결 기록 보전을 위해 삭제는 제공하지 않는다.
- 서비스 경계: 채널 원본은 `enshora_user`에 둔다. Admin API는 User API로 요청을 전달하고 User가 관리자 토큰을 검증한다.
- 제외 범위: 정산·상품/방송 관리와 Admin DB에 채널 원본을 복제하는 작업은 포함하지 않는다.

## 2. 변경 계약 · 인수 조건 (AC)
- Admin API: 관리자 인증이 필요한 `GET/POST /api/admin/channels`, `PATCH /api/admin/channels/{id}`를 제공한다.
- User API: `POST/PATCH /api/channels` 관리 경로를 추가한다. 채널 필드는 `name`, `description`, `avatar_emoji`, `avatar_url`, `banner_url`이다.
- Admin API는 설정된 User API 주소로 요청을 전달하며 `enshora_admin`에 채널 원본을 저장하지 않는다.
- DB: User 스키마 기준 파일에 소개글·배너 필드를 반영하고 기존 DB용 추가 마이그레이션을 제공한다. 기존 채널 값은 `NULL`로 유지한다.
- 화면: 관리자 메뉴의 채널 관리에서 목록·빈 상태·오류 상태를 보여주고 새 채널 등록과 정보 수정을 제공한다.
- AC-01: 비관리자 요청은 쓰기 거절되고, 관리자 요청은 User DB의 채널 정보에 반영된다.
- AC-02: 등록·수정한 채널이 관리자 화면과 기존 상품/방송 채널 선택 목록에 나타나고 공개 채널 응답에서 소개글·배너를 제공한다.
- AC-03: 삭제 API나 DB 직접 쓰기 없이 기존 팔로우·상품·방송 참조를 보존한다.

## 3. 수정 파일 · 검증 · 복구
- 프론트엔드: `frontend/src/features/admin/` 채널 API, `AdminChannelsPage.vue`, 관리자 라우터·메뉴.
- Admin 백엔드: `backend/admin/channels/` 프록시 라우터·요청 전달, 설정·앱 수명주기·`.env.example`.
- User 백엔드·DB: `backend/user/catalog/` 관리자 쓰기 API·스키마, `backend/user/sql/003_user_schema.sql` 기준 스키마와 `006_channel_store_profile.sql` 추가 마이그레이션.
- 문서: `SPEC.md`, 완료 후 `REVIEW.md`.
- 검증 계획: 관리자/비관리자 API 권한 및 CRUD, 프론트 API 호출 테스트, 저장소 `AGENTS.md`의 백엔드·프론트 필수 검증 명령.
- 데이터 영향: User DB에 채널 신규 행 또는 프로필 필드 수정이 남는다. 기존 행/연결 삭제는 없다.
- 복구: 추가 컬럼은 nullable이라 기존 행과 호환된다. 배포 후 API를 되돌려도 데이터 보전을 위해 컬럼은 자동 삭제하지 않는다. 신규 채널 행도 참조 여부를 확인한 뒤 별도 승인된 정리 작업으로 처리한다.
- 공유: `backend/user/` 담당자에게 관리자 전용 채널 쓰기 계약과 User DB 소유권을 공유한다.
