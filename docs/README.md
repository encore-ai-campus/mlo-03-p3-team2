# Enshora 문서 안내 (`docs/`)

이 폴더의 문서는 **번호 순서대로 읽으면 저장소 구조·데이터 모델·배포·데이터 파이프라인·디자인 기준을 한 번에 파악**할 수 있도록 정리되어 있습니다.

## 읽는 순서

1. **[01-service-rdb-boundaries.md](01-service-rdb-boundaries.md)** — 동일 MariaDB 서버 안에서 서비스별 논리 DB를 나누는 RDB 설계 기준 ([SQL 모음](DB/README.md), 현재 `v2` 기준 스키마: [backend/user/sql/001_schema.sql](../backend/user/sql/001_schema.sql))
2. **[02-live-zero-downtime-deploy.md](02-live-zero-downtime-deploy.md)** — 블루-그린 무중단 배포 및 라이브(WebSocket/WebRTC) 운영 원칙 (상세 파이프라인: [infra/jenkins/README.md](../infra/jenkins/README.md))
3. **[03-shorts-media-collection.md](03-shorts-media-collection.md)** — 쇼츠 미디어 수집·메타데이터·Nginx SMB 서빙 구성
4. **[04-logstash-usage.md](04-logstash-usage.md)** — Logstash 콘솔 실습 및 Elasticsearch 9.6.0 TLS 키스토어 연동 안내
5. **[05-디자인.md](05-디자인.md)** / **[05-DESIGN.md](05-DESIGN.md)** — Enshora 디자인 시스템 및 UI 아키텍처 명세서 (한글 / 영문)

## 하위 폴더

- **[DB/](DB/README.md)**: 서비스별 논리 DB 생성·이관 SQL (`001_create_service_databases.sql`, `002_migrate_legacy_enshora.sql`)
- **[images/](images/)**: 시스템 아키텍처 등 문서용 이미지 자산
- **[load-tests/](load-tests/)**: 검색(MariaDB vs Elasticsearch)·라이브 송출(P2P vs MediaMTX) 부하 테스트 측정 결과 및 CSV

## 함께 보면 좋은 저장소 문서

- 프로젝트 개요: [README.md](../README.md)
- 개발 규칙 및 검증 명령: [AGENTS.md](../AGENTS.md)
- 백엔드 서비스 구성(`user`·`admin`·`video`·`live`): [backend/README.md](../backend/README.md)
- 프론트엔드 실행·화면 안내: [frontend/README.md](../frontend/README.md)
- VM 자동 초기 세팅(`00-common.sh` ~ `07-mongo.sh`): [infra/vm-bootstrap/README.md](../infra/vm-bootstrap/README.md)
- Jenkins 블루-그린 배포 스크립트: [infra/jenkins/README.md](../infra/jenkins/README.md)
