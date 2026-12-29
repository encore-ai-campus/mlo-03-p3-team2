# 관리자 Hadoop·Spark 상태와 머신러닝 통계 — PLAN

- 위험도 **R3** (Admin DB 스키마 추가) · 담당 관리자 백엔드·프론트엔드 · 상태 작업자 승인 · 로컬 구현

## 1. 목적과 범위

- 관리자 메뉴에 **Hadoop·Spark 상태**와 **머신러닝 통계**를 추가하고 Admin OpenAPI에도 같은 이름의 태그를 추가한다.
- [인프라 문서](../../../infra/README.md)의 Hadoop·Spark 배치와 팀 Excalidraw의 상태 조회 설계를 따른다. `master-01`의 HDFS NameNode(9870), YARN ResourceManager(8088), Spark History(18080) 접근 여부는 Admin이 실행되는 환경에서 확인한다.
- 팀 Excalidraw의 기간·방송별 통계 흐름은 Kafka → Spark Streaming → HDFS Bronze → Spark Batch → Silver → Spark Batch → Gold → 결과 적재 잡 → Admin DB → Admin API다. README는 이 흐름을 설명하고, SPEC·파이프라인 문서와 실제 잡 파일 기준으로는 연결이 확인되지 않았다.
- 12월 18일 회의와 관리자 화면설계서 SCR-14에 따라 채팅 감성 분석을 ML 결과 연동의 첫 후보로 잡는다. [프로젝트 범위](../../../INTENT.md)에서 감성 분석·판매 예측 모델 서빙은 후속 검토로 정했으며, 이번 안은 제공된 분석 결과 조회를 다룬다.

## 2. 변경 계약과 인수 조건

| 탭 | 조회 API | CRUD 대상 |
| --- | --- | --- |
| Hadoop·Spark 상태 | `GET /api/admin/pipeline/status`에서 HDFS 저장소 상태, YARN 노드·작업 현황, Spark 최근 실행 이력과 확인 시각 표시 | `/api/admin/pipeline/monitors`에서 표시 이름, 수집기 유형 또는 작업 이름, 표시 여부를 관리 |
| 머신러닝 통계 | `GET /api/admin/analytics/results`에서 KST 기간·방송별 Gold 집계(확정 판매 수량·상품 결제 금액·채팅 수)와 제공된 채팅 감성 분석 결과 조회 | `/api/admin/analytics/reports`에서 리포트 이름, 기간, 방송, 지표 필터를 관리 |

- CRUD 공통 계약은 목록·상세 `GET`, 생성 `POST`(201), 부분 수정 `PATCH`, 삭제 `DELETE`(204)이며 저장 항목만 삭제한다.
- 상태 조회는 서버 설정으로 지정한 HDFS NameNode·YARN ResourceManager·Spark History Server에 제한 시간 내 읽기 요청을 보낸다. CRUD 입력은 유형과 이름으로 제한한다.
- 확인 중인 시청 연결·체류·녹화 재생 지표는 수집 계약을 확정할 때 추가한다. 결제 집계는 `order_items.source_broadcast_id`로 귀속된 품목을 결제 시각에 따라 집계하고 배송비를 제외한다. 세션·녹화영상 귀속은 별도 계약이 필요하다.
- Gold와 ML 결과는 Admin DB에 제공되는 조회본을 사용한다. 원본 소유자와 키·기간 단위·갱신 계약을 맞추고, 모델 결과에는 모델명·버전·실행 시각·결과 기준 기간을 표시한다.
- 감성 분석은 분류 완료 건수를 분모로 긍정·중립·부정 비율을 표시하고, 분류 완료·전체 접수 건수를 함께 표시한다.
- AC-01. 기존 관리자 인증으로 두 탭에 접근한다. 탭별 CRUD와 새로고침 이후 저장값을 확인하고 미인증 요청은 기존 인증 오류를 반환한다.
- AC-02. 연결 설정 없음, 조회 실패, 수집 전, 집계 완료 후 0건을 구분한다. 배치 통계에 마지막 집계 성공 시각을 표시하고, 기존 5초 지연 목표는 Kafka 실시간 대시보드에 적용한다.
- AC-03. 읽기 전용 상태·통계 데이터는 CRUD의 영향을 받지 않는다. 기존 관리자 방송·다시보기·상품 화면과 실시간 대시보드가 동작한다.

## 3. 구현·검증·복구

- `backend/admin/`에 인증된 라우터, SQLAlchemy Core Raw SQL, Admin 전용 추가 DDL을 작성한다. 수집 주소 설정이 추가되면 `.env.example`에 반영한다.
- `frontend/`의 관리자 메뉴·라우터·API 모듈에 두 탭을 연결하고, 구현 후 `SPEC.md`·`REVIEW.md`와 루트 진행 인덱스를 갱신한다.
- 기존 Admin 테이블과 기존 API 계약을 유지한다. 새 저장 테이블을 검증 환경에 먼저 적용하고, 롤백은 앞선 Admin·프론트 배포본으로 되돌리며 추가 테이블은 보존한다.
- AGENTS.md의 백엔드 Ruff·pytest, 프론트 test·build를 실행한다. 인증, CRUD, 부분 갱신, 수집 실패 및 통계 빈 상태를 검증한다.
- 인프라·파이프라인 담당과 읽기 주소·접근 권한, Gold 적재 주기·지표 정의, 사용 가능한 ML 결과와 갱신 방식을 확인한다.
- 구현 전 운영 기준 브랜치의 관리자 API와 진행 중인 로컬 변경을 비교한다. 작업 번호는 `origin/main`에 등록된 014번 방송 조회 변경과 겹치지 않도록 015를 쓴다.
