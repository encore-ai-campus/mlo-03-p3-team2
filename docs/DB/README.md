# Enshora 서비스별 DB 생성 초안

[001_create_service_databases.sql](001_create_service_databases.sql)은 `testdb-01`의
`enshora` 스키마와 백엔드 `main`의 `ff5f9a6`을 대조해 만든 MariaDB 10.11용 DDL이다.
DB 네 개와 테이블 아홉 개를 생성한다. [서비스별 설계와 실제 테스트 DB 대조 결과](../service-rdb-boundaries.md)

| 서비스 | DB | 원본 테이블 | 조회용 테이블 |
| --- | --- | --- | --- |
| 관리자 API | `enshora_admin` | `admin_accounts` | 없음 |
| 실시간 영상 API | `enshora_live` | `live_broadcasts` | 없음 |
| 다시보기·쇼츠 API | `enshora_video` | `live_videos`, `short_videos` | `broadcast_catalog` |
| 기존 서비스 API | `enshora_user` | `users`, `live_products` | `broadcast_catalog`, `video_search_items` |

## 전환 시 반영할 변경

- 관리자 인증은 `admin_accounts`를 사용한다. 기존 `users`에서 역할별로 계정을 나누고 ID와
  비밀번호 해시를 보존한다. 로그인 ID와 이메일의 고유성은 각 DB 안에서 적용한다.
- 상품 조회와 다시보기 쿼리는 로컬 `broadcast_catalog`에서 방송 키와 제목을 읽는다.
  상품 행의 `broadcast_key`는 조회본에서 가져오도록 바꾸며, 상품 등록·수정 응답의 기존 필드도 유지한다.
  방송 검색은 `video_search_items`와 같은 DB의 방송·상품 테이블을 사용한다.
- 실시간 방송의 상태 컬럼을 추가하고 새 방송 ID는 500부터 발급한다. 기존 방송 ID는 명시적으로
  이관하며, 그보다 큰 ID가 있으면 이후 채번이 해당 ID를 넘도록 한다. 송출과 채팅의 연결 상태는
  실행 프로세스가 관리한다. 채팅의 로그인 확인은 소유 서비스의 인증 API로 연결한다.
- 다시보기 테이블에는 `recorded`, `replay`를 옮긴다. 기존 방송 검색 결과의 `live`, `replay` 행은
  검색 조회본으로 옮기면서 영상 ID를 유지한다. 방송 조회본을 먼저 채운 뒤 참조 행을 넣는다.

## SQL 적용 범위

이 파일은 네 대상 DB가 없는 환경에서 검토 후 실행할 초기 스키마다. 같은 이름의 DB가 있으면
실행 전에 실제 구성을 확인한다. MariaDB DDL은 파일 단위로 함께 롤백되지 않으므로 중간 오류가
나면 생성된 객체를 확인한 뒤 재개한다. SQL 파일을 스키마 변경 이력으로 관리한다.

이 초안에는 스키마 생성문만 들어 있다. 기존 데이터 이관, DB 계정·권한 설정, API 연결 전환과
Outbox·Kafka 연결은 별도 작업이다. 이번 초안은 `testdb-01`에 적용하지 않았다.
