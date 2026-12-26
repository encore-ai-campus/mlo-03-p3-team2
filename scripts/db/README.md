# Enshora 서비스별 DB 생성과 데이터 이관

[001_create_service_databases.sql](001_create_service_databases.sql)은 `enshora`를 기준으로
MariaDB 10.11용 DB 네 개와 테이블 아홉 개를 생성한다. [002_migrate_legacy_enshora.sql](002_migrate_legacy_enshora.sql)은 기존 행과 ID를 새 DB로 복사한다.
[서비스별 설계와 실제 테스트 DB 대조 결과](../../docs/01-service-rdb-boundaries.md)

| 서비스 | DB | 원본 테이블 | 조회용 테이블 |
| --- | --- | --- | --- |
| 관리자 API | `enshora_admin` | `admin_accounts` | 없음 |
| 실시간 영상 API | `enshora_live` | `live_broadcasts` | 없음 |
| 다시보기·쇼츠 API | `enshora_video` | `live_videos`, `short_videos` | `broadcast_catalog` |
| 기존 서비스 API | `enshora_user` | `users`, `live_products` | `broadcast_catalog`, `video_search_items` |

## 백엔드 연결 상태

- 관리자 API는 `admin_accounts`, 회원·상품 API는 `users`와 `live_products`를 사용한다.
- 실시간 API는 방송 생성·송출 시작·종료 상태를 `live_broadcasts`에 기록한다.
- 다시보기·쇼츠 API는 자기 DB의 영상 테이블과 `broadcast_catalog`를 조회한다.
- 방송 생성 이벤트는 Kafka에서 user/video DB의 `broadcast_catalog`로 전달한다. user DB는
  `video_search_items`도 함께 갱신한다.
- 상품 조회와 상품 등록·수정은 user DB 안에서 처리하고, 상품 ID는 기존 값을 유지한다.

## SQL 적용 범위

이 파일은 네 대상 DB가 없는 환경에서 검토 후 실행할 초기 스키마다. 같은 이름의 DB가 있으면
실행 전에 실제 구성을 확인한다. MariaDB DDL은 파일 단위로 함께 롤백되지 않으므로 중간 오류가
나면 생성된 객체를 확인한 뒤 재개한다. SQL 파일을 스키마 변경 이력으로 관리한다.

## 로컬 이관 순서

1. 원본 `enshora`와 대상 이름 네 개가 없는지 확인한다. 원본 쓰기를 중단한다.
2. 같은 MariaDB 서버의 `enshora`와 새 DB 네 개에 필요한 권한이 있는 이관 계정으로 접속한다.
3. 저장소 루트에서 두 SQL을 차례로 실행한다.

   ```sql
   SOURCE scripts/db/001_create_service_databases.sql
   SOURCE scripts/db/002_migrate_legacy_enshora.sql
   ```

4. 각 서비스 계정은 담당 DB에만 권한을 받는다. `.env`에는 `ADMIN_DB_*`, `LIVE_DB_*`,
   `VIDEO_DB_*`, `USER_DB_*`를 각각 설정한다. `DB_HOST`와 `DB_PORT`는 공통 MariaDB 주소다.
5. 백엔드 API와 사용자 조회본을 확인한 뒤 서비스별로 전환한다. Kafka 브로커가 준비되면
   `KAFKA_BOOTSTRAP_SERVERS`와 `KAFKA_BROADCAST_CONSUMER_ENABLED=true`를 설정한다.

이 SQL은 팀 testDB의 `enshora`를 읽기만 했던 설계를 기준으로 작성했다. 현재 `testdb-01`
또는 다른 DB 서버에는 적용하지 않았다. DDL은 되돌리기 편의상 초기 생성용이고, 실행 중인 서비스의
데이터를 삭제하거나 기존 테이블을 변경하지 않는다.
