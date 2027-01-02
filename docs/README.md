# Enshora 문서 안내 (`docs/`)

> **기준 문서 우선**: 범위는 [INTENT.md](../INTENT.md), `main` 구현과 계약은 [SPEC.md](../SPEC.md), 역할·절차는 [PLAN.md](../PLAN.md), 서비스별 API 표는 [06-user-api-integration.md](06-user-api-integration.md)를 먼저 확인합니다.
> `changes/`·`evidence/`·`meetings/`는 작성 당시 기록을 유지합니다.

---

## 설계 · 운영 가이드

| 문서 | 핵심 내용 |
| --- | --- |
| [01-service-rdb-boundaries.md](01-service-rdb-boundaries.md) | 4개 서비스별 논리 DB(`enshora_*`) RDB 분리 기준 ([초기화 SQL](../scripts/db/README.md)) |
| [02-live-zero-downtime-deploy.md](02-live-zero-downtime-deploy.md) | Blue/Green 무중단 배포 및 라이브 운영 원칙 ([Jenkins 안내](../infra/jenkins/README.md)) |
| [03-shorts-media-collection.md](03-shorts-media-collection.md) | 쇼츠 수집·메타데이터·Nginx SMB 서빙·Video API 연동 (`scripts/shorts/`) |
| [04-design-system.md](04-design-system.md) | 디자인 시스템 명세서 한글판 ([OpenDesign 영문판](../frontend/DESIGN.md)) |
| [05-load-tests.md](05-load-tests.md) | 라이브 송출·검색 API·상품 상세 부하테스트 요약 |
| [06-user-api-integration.md](06-user-api-integration.md) | 4개 서비스(`user`·`live`·`video`·`admin`) API와 프론트엔드 연동 표 |
| [07-user-api-frontend-handoff.md](07-user-api-frontend-handoff.md) | User API(주문·장바구니·카탈로그·상품) 프론트 연동 가이드·예시 |
| [08-infra-hardware.md](08-infra-hardware.md) | 온프레미스 노트북 7대 하드웨어 스펙·제약 및 VM 배치 실측 |
| [09-vm-cloud-migration.md](09-vm-cloud-migration.md) | 운영 VM 16대 Ubuntu 24.04 Cloud-Init 교체 및 무손실 이관 보고서 |
| [10-passive-ids-pipeline.md](10-passive-ids-pipeline.md) | Snort 3 + Fluent Bit 패시브 IDS → Kafka 수집 구조·점검·부하 실측 |
| [11-dataware-meta-sharp.md](11-dataware-meta-sharp.md) | 엔코아 DATAWARE™ META# 스키마 등록 현황과 17단계 계획 |
| [13-spark-yarn-resource-allocation.md](13-spark-yarn-resource-allocation.md) | Spark·YARN 자원 기준값, 장애 확인 순서, 변경 검증 이력 |

*(기존 12·14번 데이터 표준·사전 문서는 [data-standard/](data-standard/README.md)로 통합 이동되었습니다.)*

---

## 하위 폴더

| 폴더 | 설명 |
| --- | --- |
| [changes/](changes/README.md) | 기능·구조 변경별 SDLC 문서(`PLAN.md` · `REVIEW.md`) |
| [kafka/](kafka/README.md) | 서비스별 Kafka 토픽·키·파티션·컨슈머 그룹 계약 가이드 |
| [data-standard/](data-standard/README.md) | 데이터 표준 용어·단어 사전, Silver·Gold 데이터사전, 품질 기준, 흐름도 |
| [evidence/](evidence/) | 부하테스트·성능 검증 증거물 (`live-stream/`, `search/`, `product-detail-fanout/`) |
| [images/](images/) | 시스템 아키텍처 등 문서 이미지 자산 |

---

## 영역별 README

[README.md](../README.md) · [AGENTS.md](../AGENTS.md) · [backend/](../backend/README.md) · [frontend/](../frontend/README.md) · [pipeline/](../pipeline/README.md) · [infra/](../infra/README.md) · [infra/vm-bootstrap/](../infra/vm-bootstrap/README.md) · [infra/jenkins/](../infra/jenkins/README.md) · [scripts/db/](../scripts/db/README.md)
