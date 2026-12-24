# API별 MariaDB 연결과 데이터 전환

브랜치 `feat/product-detail-rdb-split`에서 네 FastAPI가 서비스별 DB 이름과 계정을 사용하도록
연결했다. 모든 DB는 같은 MariaDB 서버에 둘 수 있고, 각 앱은 자기 DB에만 접속한다.

## API와 데이터 경로

| 서비스 | 실행 모듈·포트 | DB | 읽기·쓰기 |
| --- | --- | --- | --- |
| 관리자 | `admin.main:app` · 8100 | `enshora_admin` | 가입·로그인·현재 계정 API가 `admin_accounts`를 읽고 쓴다. |
| 실시간 영상 | `live.main:app` · 8300 | `enshora_live` | 방송 생성·송출 시작·종료가 `live_broadcasts`를 쓴다. 활성 방송 목록은 DB 상태와 현재 시그널링 방을 함께 확인한다. |
| 다시보기·쇼츠 | `video.main:app` · 8200 | `enshora_video` | 다시보기는 `live_videos`와 같은 DB의 `broadcast_catalog`를 조인한다. 쇼츠는 `short_videos`를 읽는다. |
| 회원·상품·검색 | `user.main:app` · 8000 | `enshora_user` | 일반 회원 인증, 상품 등록·수정·검색·상세·관련 상품, 방송 검색이 이 DB를 사용한다. |

방송 생성은 live DB에 저장하고 커밋한 뒤 `broadcast-events`에 발행한다. user 소비기는 자기 DB의
`broadcast_catalog`와 `video_search_items`를, video 소비기는 자기 DB의 `broadcast_catalog`를
갱신한다. 두 소비기는 같은 토픽을 별도 consumer group으로 읽는다. 중복 메시지는 기존 행을
갱신하므로 같은 이벤트를 다시 적용해도 행이 중복되지 않는다.

실시간 채팅은 live API가 user DB를 직접 읽지 않는다. 공통 서명키로 발행된 JWT를 확인하고 토큰의
사용자 번호를 채팅 작성자로 사용한다. 계정 비활성화나 권한 변경은 토큰 만료까지 반영이 늦을 수
있으며, 기본 토큰 만료 시간은 30분이다.

HAProxy의 `/api/live/*`는 live API 8300 포트로 전달한다. 새 VM에서 실행할 때는
`APP_MODULE=live.main:app`, `APP_PORT=8300`, `SERVICE_NAME=enshora-live.service`로 FastAPI
서비스를 등록한다. 이 저장소 변경은 HAProxy 설정 파일까지만 반영하며, 원격 서비스 시작이나
HAProxy 재시작은 하지 않았다.

## 접속 설정

`backend/.env.example`을 기준으로 각 앱의 실행 환경에 다음 값을 설정한다.

```dotenv
DB_HOST=127.0.0.1
DB_PORT=3306
ADMIN_DB_NAME=enshora_admin
ADMIN_DB_USER=enshora_admin_app
ADMIN_DB_PASSWORD=
LIVE_DB_NAME=enshora_live
LIVE_DB_USER=enshora_live_app
LIVE_DB_PASSWORD=
VIDEO_DB_NAME=enshora_video
VIDEO_DB_USER=enshora_video_app
VIDEO_DB_PASSWORD=
USER_DB_NAME=enshora_user
USER_DB_USER=enshora_user_app
USER_DB_PASSWORD=
PRODUCT_DB_LAYOUT=split
```

`*_DB_USER`와 `*_DB_PASSWORD`가 비어 있으면 공통 `DB_USER`와 `DB_PASSWORD`를 사용한다. 운영에서는
서비스별 계정을 만들고 해당 DB에 필요한 권한만 부여한다. 같은 `.env`를 모든 서버에 복사하는 대신
각 API 프로세스에는 자기 DB 계정만 주입한다. 테스트의 `DATABASE_URL`은 전체 접속 주소를 지정하며,
MariaDB URL은 서비스별 DB 이름과 계정 설정이 있으면 그것으로 덮어쓴다. SQLite URL은 테스트 파일
경로를 유지한다.

## 기존 데이터 이관

팀 `testdb-01`의 원본 `enshora`는 이 작업에서 변경하지 않는다. 로컬 복제 DB 또는 승인된 전환 환경에서
원본 쓰기를 멈추고, 비어 있는 대상 네 DB에 아래 순서로 실행한다.

```sql
SOURCE docs/DB/001_create_service_databases.sql
SOURCE docs/DB/002_migrate_legacy_enshora.sql
```

이관 SQL은 관리자·일반 회원 역할을 나누고, 회원 ID와 비밀번호 해시, 방송 ID, 상품 ID, 다시보기 ID,
쇼츠 ID를 보존한다. 다시보기 DB에 복사하는 영상은 `recorded`와 `replay`이며, 기존 상품 검색 범위에
맞춰 live/replay 검색 행을 user DB에 복사한다. SQL 오류가 있으면 대상 적재를 계속하지 말고 해당
트랜잭션이 롤백됐는지 먼저 확인한다.

## Kafka와 Outbox 범위

방송 DB 커밋 뒤 Kafka를 발행하고 조회본 소비기는 Kafka 설정이 있을 때
`KAFKA_BROADCAST_CONSUMER_ENABLED=true`로 시작한다. 브로커 주소는 `KAFKA_BOOTSTRAP_SERVERS`,
토픽은 `KAFKA_BROADCAST_TOPIC`에 둔다. 상품 이벤트 발행과 마찬가지로 Outbox는 사용하지 않는다.

이 방식에서는 MariaDB 커밋 직후 프로세스가 종료되거나 Kafka가 중단되면 원본 방송은 저장됐지만
user/video 조회본에는 이벤트가 도착하지 않을 수 있다. 반대로 재전달은 소비기에서 중복 적용할 수 있다.
운영 전환에서는 토픽·소비기 lag와 조회본 행 수를 확인하고, 누락 행을 원본에서 다시 적재하는 절차가
필요하다. Outbox를 붙이는 변경은 이 브랜치 범위가 아니다.

현재 다시보기·쇼츠 API에는 등록·수정 라우트가 없다. 기존 읽기 경로만 해당 API의 DB로 옮겼으며,
새 영상 메타데이터를 관리하는 쓰기 API는 별도 기능이다.
