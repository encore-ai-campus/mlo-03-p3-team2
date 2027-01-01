# Enshora 문서 안내 (`docs/`)

이 폴더의 문서는 **번호 순서대로 읽으면 Enshora의 데이터 모델·배포·미디어 파이프라인·디자인 시스템·부하테스트 결과를 한 번에 파악**할 수 있도록 정리되어 있습니다.

## 현재 기준과 과거 기록

- 프로젝트 범위는 [INTENT](../INTENT.md), `main` 구현과 목표는 [SPEC](../SPEC.md), 서비스별 연동은 [API 표](06-user-api-integration.md)에서 확인합니다.
- [팀 역할과 작업 절차](../PLAN.md)는 루트에서 관리합니다. [개별 변경 기록](changes/)의 계획·리뷰, `evidence/`의 측정값과 회의록은 당시 경로와 내용을 유지합니다. 배포 이후 동작을 판단할 때는 현행 명세와 코드를 먼저 확인합니다.

## 읽는 순서

1. **[01-service-rdb-boundaries.md](01-service-rdb-boundaries.md)** — 동일 MariaDB 서버 안에서 4개 서비스별 논리 DB(`enshora_user`·`enshora_admin`·`enshora_video`·`enshora_live`)를 나누는 RDB 설계 기준 (초기화 안내: [scripts/db/README.md](../scripts/db/README.md))
2. **[02-live-zero-downtime-deploy.md](02-live-zero-downtime-deploy.md)** — 블루-그린 무중단 배포 및 라이브(WebSocket/WebRTC) 운영 원칙 (상세 파이프라인: [infra/jenkins/README.md](../infra/jenkins/README.md))
3. **[03-shorts-media-collection.md](03-shorts-media-collection.md)** — 쇼츠 미디어 수집·메타데이터·Nginx SMB 서빙 및 Video API 연동 구성 (수집 스크립트: `scripts/shorts/`)
4. **[04-design-system.md](04-design-system.md)** — Enshora 디자인 시스템 및 UI 아키텍처 명세서 (한글판, OpenDesign 영문 기준서: [frontend/DESIGN.md](../frontend/DESIGN.md))
5. **[05-load-tests.md](05-load-tests.md)** — 라이브 송출·검색 API·v1 상품 상세 부하테스트 요약 및 증거물 안내
6. **[06-user-api-integration.md](06-user-api-integration.md)** — 4개 서비스(`user`·`live`·`video`·`admin`) API와 프론트엔드 화면 연동 현황
7. **[07-user-api-frontend-handoff.md](07-user-api-frontend-handoff.md)** — 주문·카탈로그·상품·장바구니 등 User API 프론트 연동 가이드 (요청·응답 예시와 오류 처리)
8. **[08-infra-hardware.md](08-infra-hardware.md)** — 온프레미스 노트북 7대의 하드웨어 스펙, 하이브리드 CPU(P/E 코어)·네트워크·GPU 운용 제약 및 호스트별 VM 배치 현황
9. **[09-vm-cloud-migration.md](09-vm-cloud-migration.md)** — 운영 VM 16대 Ubuntu 24.04 Cloud-Init 전면 교체 배경, 이미지 벤치마크, 무손실 이관 절차 및 교체 전·후 RAM/디스크/HDFS 이점 정리
10. **[10-passive-ids-pipeline.md](10-passive-ids-pipeline.md)** — `haproxy-01` 네이티브 Snort 3 + Fluent Bit 패시브 IDS → Kafka(`enshora.security.network.v1`) 수집 아키텍처, 설치·점검·롤백 절차 및 실운영 부하 실측 결과
11. **[11-dataware-meta-sharp.md](11-dataware-meta-sharp.md)** — 엔코아 상용 메타데이터 관리 솔루션 **DATAWARE™ META#** 도입 계획, Enshora 스키마 등록 현황과 다음 작업
12. **[12-data-standard-terms.md](data-standard/12-data-standard-terms.md)** — META#에 등록할 결제·시청 지표의 표준 이름, 정의, 데이터 형식
13. **[13-spark-yarn-resource-allocation.md](13-spark-yarn-resource-allocation.md)** — Spark·YARN 자원 기준값, 장애 확인 순서, 변경 검증과 이력
14. **[14-lake-data-dictionary.md](data-standard/14-lake-data-dictionary.md)** — HDFS Silver·Gold 표의 컬럼 설명, 한 행의 단위, 원본과 계산 방법

## 하위 폴더

- **[changes/](changes/README.md)**: 기능·구조 변경별 SDLC 문서(`PLAN.md` · `REVIEW.md`)
- **[kafka/](kafka/README.md)**: 서비스별 Kafka 토픽·키·파티션·컨슈머 그룹 계약 가이드
- **[images/](images/)**: 시스템 아키텍처 등 문서용 이미지 자산
- **[evidence/](evidence/)**: 부하테스트·성능 검증 증거물 모음 (`live-stream/`, `search/`, `product-detail-fanout/`)
- **[data-standard/](data-standard/)**: 데이터 표준 문서(12번·14번)와 엑셀 모음. 이름을 정할 때는 [12-data-standard-terms.md](data-standard/12-data-standard-terms.md)를 먼저 따름
  - `standard-word-list.xlsx`: 팀 표준 사전 초안(단어·용어·동의어·공통코드·컬럼 연결)
  - `meta-sharp-table-column.xlsx`: META#에 등록한 테이블·컬럼 목록
  - `META_team2_형태소분석_검토전_20261231.xlsx`: META# 자동 분석 결과(검토 전, 틀린 이름이 섞여 있음)

## 함께 보면 좋은 저장소 문서

- 프로젝트 개요: [README.md](../README.md)
- 개발 규칙 및 검증 명령: [AGENTS.md](../AGENTS.md)
- 백엔드 서비스 구성(`user`·`admin`·`video`·`live`): [backend/README.md](../backend/README.md)
- 프론트엔드 실행·화면 안내: [frontend/README.md](../frontend/README.md) · OpenDesign 명세서: [frontend/DESIGN.md](../frontend/DESIGN.md)
- DB 생성·이관 SQL 스크립트: [scripts/db/README.md](../scripts/db/README.md)
- 인프라 구축·운영 순서 안내: [infra/README.md](../infra/README.md)
- VM 자동 초기 세팅(`00-common.sh` ~ `19-ids-sensor.sh`, `08-minio-win.ps1`): [infra/vm-bootstrap/README.md](../infra/vm-bootstrap/README.md)
- Jenkins 블루-그린 배포 스크립트: [infra/jenkins/README.md](../infra/jenkins/README.md)
