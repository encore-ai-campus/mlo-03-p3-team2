# 엔코아 DATAWARE™ META# 메타데이터 관리 솔루션 도입 계획

> 목표는 17단계 전체 수행과 팀 표준 사전 구축입니다. 2027-01-04에 후속 진행 가능 여부를 확인합니다.
>
> 기준일: `2026-12-31` · 상태: **스키마 등록 완료 · 6단계(형태소 분석)까지 완료** · 공식 제품 안내: [엔코아 - DATAWARE™ - META#](https://www.en-core.com/product/meta)

Enshora의 4개 MSA 서비스 논리 DB와 데이터 파이프라인 전반에 체계적인 데이터 표준·메타데이터 거버넌스를 적용하기 위해, 엔코아(en-core)의 **DATAWARE™ META#** 도입 배경·제공 방식·제품 개요·적용 방향 및 등록 현황을 정리한 문서입니다.

> 도입 계획과 등록 현황을 함께 정리합니다. 표준 용어의 뜻은 [12-data-standard-terms.md](data-standard/12-data-standard-terms.md)를 따릅니다.

---

## 1. 도입 배경 및 제공 방식

### 엔코아 교육생 프로젝트 지원 도입 (제공 서버 · 학생 계정 이용)
- **상용(유료) 솔루션의 교육 프로젝트 제공**: **DATAWARE™ META#**는 기업·공공기관의 데이터 거버넌스 구축에 사용되는 엔코아의 **유료 상용 메타데이터 관리 소프트웨어**(웹 기반, GS인증 1등급)입니다.
- **제공 및 이용 방식**: 본 팀은 **엔코아(플레이데이터) 교육 과정 교육생**으로, **엔코아 측에서 프로젝트 학생들을 위해 META# 서비스 서버를 열어주고, 팀원들이 발급받은 학생 계정으로 웹 포탈에 접속해 서비스를 사용하는 방식**으로 제공받았습니다.

### 왜 Enshora에 메타데이터 관리 도구가 필요한가
- **분산된 4개 MSA 논리 DB 관리**: Enshora는 `db-01`(MariaDB 10.11) 내에 `enshora_user`·`enshora_live`·`enshora_video`·`enshora_admin` 4개 서비스 논리 DB와 Hive Metastore 백엔드 DB(`metastore`)를 함께 운영하며, 별도 검증용 DB(`testdb-01`)도 운용 중입니다([01-service-rdb-boundaries.md](01-service-rdb-boundaries.md), [08-infra-hardware.md](08-infra-hardware.md)).
- **CDC·로컬 조회본·분석 파이프라인 정합성 유지**: Debezium CDC → Kafka → 서비스별 로컬 조회본·MongoDB·Elasticsearch·HDFS(Bronze/Silver/Gold)로 데이터가 복제·가공되므로([kafka/README.md](kafka/README.md), [SPEC.md](../SPEC.md)), 공통 식별자(`product_id`, `broadcast_id`, `order_id` 등)와 컬럼 정의·타입 변경의 영향도를 체계적으로 추적할 필요가 있습니다.
- **수동 문서 관리의 한계 보완**: 현재는 `AGENTS.md` 네이밍 규칙, 각 서비스 `sql/*.sql` DDL, `docs/01-service-rdb-boundaries.md`, `SPEC.md` 등 텍스트 문서와 SQL 파일 중심으로 스키마를 관리하고 있어, 표준 준수율 점검이나 표준·모델·실DB 간 갭(Gap) 분석을 자동화하기 어렵습니다.

---

## 2. DATAWARE™ META# 제품 개요 및 주요 기능

공식 제품 소개([엔코아 - DATAWARE™ - META#](https://www.en-core.com/product/meta)) 기준, DATAWARE™ META#는 **개괄모델부터 DBMS까지 데이터 아키텍처 전 프로세스의 메타데이터를 웹 기반 포탈로 일관성 있게 통제·관리**하는 메타데이터 관리 솔루션(Meta Data Management Solution)입니다.

| 기능 영역 | 공식 제공 기능 요약 |
| --- | --- |
| **01. 데이터 표준 관리** | 멀티 표준분류체계별 표준 사전 관리, 표준단어·도메인·용어·금칙어 관리, 통합/개별 검색 및 변경 이력 조회, 표준 항목 형태소 분석(자동 분할) 및 추천 |
| **02. 데이터베이스 정보 관리** | 데이터 모델의 DB 반영 스크립트(DDL) 생성 지원, DB 스키마 정보 수집, 개발·테스트·검증·운영 DB 환경별 관리 |
| **03. 데이터 구조 관리** | 주제영역 및 데이터 모델 관리, DA Alignment 관리, 데이터 구조 품질 검증, 모델 Viewer 지원 |
| **04. 영향도 분석** | 메타데이터 간 연관 정보 분석, 표준 준수율 및 표준·모델·DB 간 갭(Gap) 분석 |
| **05. 관리자 기능** | DB 수집 작업 스케줄러, 사용자·권한 정보 관리, 메뉴 및 역할 관리 |
| **06. 연계 및 확장성** | 기관 메타데이터 자동 수집, 중앙 메타 연계, 모델링 도구(DA#)·애플리케이션 영향도 분석·데이터 품질관리(DQ#)·데이터 흐름관리 등 연계 자동화 |

- **웹 포탈 및 운영 편의성**: 다양한 OS·브라우저를 지원하는 웹 기반 포탈(GS인증 1등급)을 제공하며, 모든 메타데이터의 엑셀(Excel) 일괄 업로드·다운로드와 현황 대시보드를 지원합니다.

---

## 3. Enshora 적용 방향 (도입 목표 범위)

현재 Enshora 아키텍처와 엔코아 제공 서버·학생 계정 이용 환경을 기준으로 우선 검토하는 적용 범위는 아래와 같습니다.

1. **Enshora 데이터 표준 사전 수립**
   - 회원·상품·카탈로그·방송·스튜디오·채팅·주문·결제·영상 자산·관리자 통계 도메인의 표준단어·도메인·용어를 META#에 등록해 팀 전체(기획·프론트·백엔드·인프라)의 공통 용어 기준으로 활용합니다.
2. **4개 MSA 논리 DB 스키마 등록 및 현행화**
   - 운영 `db-01`의 4개 MSA 논리 DB(`enshora_user`·`enshora_live`·`enshora_video`·`enshora_admin`)와 검증 `testdb-01`의 테이블·컬럼 메타데이터를 META#에 등록·관리하는 방안을 검토합니다.
   - 엔코아 제공 서버에서 팀 내부 DB로의 직접 수집 가능 여부는 네트워크·권한 분석 후 결정하며, 직접 연동이 제한되는 경우 DDL(`backend/*/sql/*.sql`)·엑셀 일괄 업로드 기반의 현행화 워크플로를 적용합니다.
3. **표준 준수율 점검 및 변경 영향도 사전 분석**
   - 신규 테이블·컬럼 추가 또는 스키마 변경 전 표준·모델·DB 간 갭(Gap) 분석과 연관 메타데이터 영향도를 확인해 MSA 서비스·CDC 소비자 깨짐 위험을 줄입니다.
4. **웹 포탈 협업 및 산출물 공유**
   - 웹 포탈 현황 화면과 엑셀 업/다운로드를 통해 백엔드(`user`·`live`·`video`·`admin`) 담당자 간 스키마 정의서 공유, 리뷰, 프로젝트 산출물 정리를 효율화합니다.

---

## 4. 등록 현황과 다음 작업

- 자동화대상 `team2`에 엑셀로 스키마 4개, 테이블 43개, 컬럼 315개를 등록했습니다. 팀 내부 DB를 직접 수집할 수 있는지는 확인하지 않았습니다.

| 스키마 | 테이블 수 |
| --- | ---: |
| `enshora_user` | 11 |
| `enshora_live` | 10 |
| `enshora_video` | 2 |
| `enshora_admin` | 20 |

- 17단계 중 1~6단계(형태소 분석까지)를 마쳤습니다. 7단계(단어 정의)는 실행했으나 결과를 확인하지 못했고, 8단계부터는 실행하지 않았습니다.
- 1단계를 실행한 뒤에는 스키마 구성이 잠겨 테이블과 컬럼을 바꿀 수 없습니다.
- 등록 뒤 추가된 `enshora_live.broadcasts.is_recording_enabled`(녹화 여부)는 등록본과 두 엑셀(표준·업로드용)에 없습니다.
- 남은 순서는 [064 PLAN](changes/064-meta-sharp-standard-dictionary/PLAN.md)에 있습니다.

| 엑셀 | 용도 |
| --- | --- |
| [표준 엑셀 초안](data-standard/standard-word-list.xlsx) | 팀이 정리한 단어·용어·동의어·공통코드·컬럼 연결 |
| [META# 업로드용 엑셀](data-standard/meta-sharp-table-column.xlsx) | META#에 등록한 테이블·컬럼 목록 |
| [형태소 분석 결과](data-standard/META_team2_형태소분석_검토전_20261231.xlsx) | META# 자동 분석 결과와 고칠 이름 목록(검토 전) |

---

## 5. 참고 문서

- 공식 제품 소개: [엔코아 - DATAWARE™ - META#](https://www.en-core.com/product/meta)
- Enshora 서비스별 RDB 설계 기준: [01-service-rdb-boundaries.md](01-service-rdb-boundaries.md)
- 팀 인프라 하드웨어 및 VM 배치 현황: [08-infra-hardware.md](08-infra-hardware.md)
- Kafka 토픽 및 CDC 계약 가이드: [kafka/README.md](kafka/README.md)
- 시스템 명세 (`main` 기준선): [SPEC.md](../SPEC.md)
