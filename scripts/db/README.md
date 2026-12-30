# Enshora 서비스별 DB 초기화 안내 (`scripts/db/`)

현행 `v2` MSA 구조에서는 각 서비스 폴더 아래 `backend/<서비스>/sql/`에 정의된 DDL을 공식 스키마 단일 출처로 사용합니다. 서비스별 RDB 경계와 동기화 구조는 [docs/01-service-rdb-boundaries.md](../../docs/01-service-rdb-boundaries.md)를 참고하세요.

---

## 1. 현행 4개 서비스 DB 초기화 순서 (`backend/<서비스>/sql/`)

MariaDB 10.11(`db-01`, `192.168.0.169:3306`)에서 각 서비스 논리 DB(`enshora_user`, `enshora_live`, `enshora_video`, `enshora_admin`)와 최소 권한 계정을 생성한 뒤 아래 순서대로 DDL을 적용합니다.

| 서비스 | 대상 DB | 적용할 SQL 파일 (기본 DDL) | 비고 |
| --- | --- | --- | --- |
| **User** | `enshora_user` | 1. [backend/user/sql/003_user_schema.sql](../../backend/user/sql/003_user_schema.sql)<br>2. *(선택·테스트)* [004_user_demo_seed.sql](../../backend/user/sql/004_user_demo_seed.sql) | 원본 8개 + 방송 조회본 2개. `001_schema.sql`·`002_demo_seed.sql`은 과거 공용 `enshora` 호환 테스트용 |
| **Live** | `enshora_live` | 1. [backend/live/sql/001_schema.sql](../../backend/live/sql/001_schema.sql) | 원본 6개 + 보조/조회본 4개. `002_import.sql`·`004_verify.sql`은 과거 공용 `enshora` DB 이관·대조 전용 |
| **Video** | `enshora_video` | 1. [backend/video/sql/001_schema.sql](../../backend/video/sql/001_schema.sql) | `video_assets` + `broadcast_catalog` |
| **Admin** | `enshora_admin` | 1. [backend/admin/sql/001_admin_accounts.sql](../../backend/admin/sql/001_admin_accounts.sql)<br>2. [002_admin_realtime.sql](../../backend/admin/sql/002_admin_realtime.sql)<br>3. [003_admin_lists.sql](../../backend/admin/sql/003_admin_lists.sql)<br>4. [004_admin_analytics.sql](../../backend/admin/sql/004_admin_analytics.sql)<br>5. [005_admin_realtime_v2.sql](../../backend/admin/sql/005_admin_realtime_v2.sql) | 계정·실시간 투영·목록 조회본·통계/모니터링 테이블 |

### 교차 DB 초기 조회본 적재 (선택, 위 기본 DDL 모두 생성 후 실행)

두 SQL은 다른 서비스 DB를 읽어 조회본을 채우므로 **4개 DB의 기본 DDL을 모두 생성한 뒤** 양쪽 DB 읽기 권한이 있는 계정으로 실행합니다.

1. `enshora_live.category_catalog` 동기화: [backend/live/sql/003_catalog.sql](../../backend/live/sql/003_catalog.sql) (`enshora_user.categories` 읽기 필요)
2. `enshora_user` 방송 조회본 초기 적재: [backend/user/sql/005_bootstrap_live_catalog.sql](../../backend/user/sql/005_bootstrap_live_catalog.sql) (`enshora_live` 방송 테이블 읽기 필요, Kafka 워커 오프셋 초기화와 함께 수행)

> **주의**: MariaDB DDL은 파일 단위로 자동 롤백되지 않습니다. 운영 DB에 적용하기 전 반드시 백업을 확보하고, 중복 실행 시 기존 객체 상태를 확인하세요.

---

## 2. 서비스별 환경변수 설정 기준

각 서비스는 자신의 `.env` 파일에서 독립 DB 접속 정보를 읽습니다(상세 키는 각 폴더의 `.env.example` 참고).

- **`user` · `live` · `video`**: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` (또는 `DATABASE_URL`)
- **`admin`**: `ADMIN_DATABASE_URL` (Jenkins Secret file `enshora-admin-env`에서 주입)
- **Kafka 조회본 워커**: `user`·`live`·`video`는 `KAFKA_BOOTSTRAP_SERVERS`, `admin`은 `ADMIN_KAFKA_BOOTSTRAP_SERVERS`를 설정한 뒤 전용 systemd 워커 실행 ([docs/kafka/README.md](../../docs/kafka/README.md))

---

## 3. 이 폴더(`scripts/db/`)의 레거시 · 임시 파일 안내

아래 파일들은 **과거 `v1` 6테이블 구조(`live_products`, `live_broadcasts`, `live_videos`, `short_videos`) 또는 임시 작업용**으로 남아 있는 아카이브입니다. **신규 `v2` MSA 환경 구축에는 사용하지 마세요.**

| 파일 | 성격 | 설명 |
| --- | --- | --- |
| [001_create_service_databases.sql](001_create_service_databases.sql) | 레거시 (`v1`) | 과거 `v1` 테이블명 기준 4개 DB·9개 테이블 생성 초안 |
| [002_migrate_legacy_enshora.sql](002_migrate_legacy_enshora.sql) | 레거시 (`v1`) | 과거 `v1` `enshora` → 4개 DB 복사 이관 스크립트 |
| [temp_admin_metrics.sql](temp_admin_metrics.sql) | 임시 참고용 | 관리자 지표 점검용 임시 SQL |
