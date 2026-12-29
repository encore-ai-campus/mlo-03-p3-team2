# PLAN.md — Enshora 작업 진행 인덱스

> **이 문서의 역할**: 팀 역할 분담과 **현재 진행·완료된 변경(`docs/changes/`)을 한눈에 추적하는 인덱스**입니다.
>
> - **작업 발굴과 시작**: 미리 번호가 붙은 과제 목록을 따르지 않고, 팀원이 [INTENT.md](INTENT.md)·[SPEC.md](SPEC.md)와 실제 화면·코드를 직접 확인해 필요한 작업을 찾아 제안합니다.
> - **상세 구현 계획 위치**: `R2`~`R3` 작업은 코드 수정 전 **[docs/changes/<번호>-<작업명>/](docs/changes/README.md)** 폴더에 `PLAN.md`를 짧게 작성해 **작업자 본인이 확인·승인**한 뒤 구현하고, 완료 후 `REVIEW.md`를 남겨 아래 표에 등록합니다(외부 리뷰어 승인 대기는 없음).

---

## 1. 팀 역할 분담

| 이름 | GitHub ID | 역할 | 주 담당 영역 |
| --- | --- | --- | --- |
| **조경호** | `naelonambul` | **총괄 · 인프라 · 트러블슈팅** *(쇼츠·다시보기 백엔드 겸직)* | 아키텍처·장애/충돌 해결, `backend/video/`(쇼츠·다시보기), `infra/`·Jenkins·DB·Kafka·ES·Mongo·Hadoop/Spark |
| **전희정** | `gmlwjd0055` | **서비스 백엔드** | `backend/user/` 핵심 커머스·회원·카탈로그·상품·채팅·주문 API, Raw SQL·테스트 |
| **이세훈** | `hun117` | **라이브 백엔드** | `backend/live/`·스튜디오 송출·실시간 방송/미디어 API, Raw SQL·테스트 |
| **이자연** | `naturedevworks` | **기획 · 프론트엔드 · 어드민 백엔드** | `INTENT.md` 작성, 화면·기능 요구사항 정리, `frontend/`(이용자·관리자 UI)·API 연동, `backend/admin/` 관리자 API, 인수 조건(AC) 확인, 회의록·문서 관리 |

---

## 2. 작업 진행 순서

1. [INTENT.md](INTENT.md)의 우선순위와 [SPEC.md](SPEC.md)의 현재 구현 상태를 기준으로 직접 해결할 문제나 기능을 선정합니다.
2. [AGENTS.md 2장](AGENTS.md#2-작업-위험도tier와-기록승인-기준)에서 위험도(`R1`~`R3`)와 필요한 기록·승인 기준을 확인합니다.
3. `R2`~`R3` 작업이면 `docs/changes/<번호>-<작업명>/PLAN.md`를 간결하게 정리해 작업자 확인·승인 후 아래 표에 등록·구현하고, 완료 후 `REVIEW.md`에 검증·리뷰 결과를 짧게 남깁니다(다른 담당자 영역이나 공용 DB·인프라에 영향이 있으면 공유).
4. 구현·검증 완료 후 PR에 변경 문서 링크를 첨부하고, API·DB 계약이 바뀌었으면 [SPEC.md](SPEC.md)를 함께 갱신합니다.

---

## 3. 활성 변경 기록 (`docs/changes/`)

진행 중이거나 완료된 변경 폴더를 아래 표에 직접 추가합니다. 작성법과 템플릿은 [docs/changes/README.md](docs/changes/README.md)를 참고하세요.

| 변경 폴더 | 요약 | 위험도 | 상태 | 담당 |
| --- | --- | :---: | :---: | --- |
| [002-member-cart-edit](docs/changes/002-member-cart-edit/PLAN.md) | 회원 장바구니 수량 변경·상품 삭제 | R2 | 구현 및 검증 완료 | 전희정 |
| [003-debezium-bootstrap](docs/changes/003-debezium-bootstrap/PLAN.md) | Kafka 4.4.0에서 Debezium 3.8.0.Final VM 설치 | R3 | 구현 및 배포 검증 완료 | 인프라 |
| [003-kafka-topology](docs/changes/003-kafka-topology/PLAN.md) | 사전 MSA Kafka 9개 토픽·키·파티션·컨슈머 그룹 설계 및 생성 | R3 | 구현 및 검증 완료 | 조경호 |
| [004-msa-video-service](docs/changes/004-msa-video-service/PLAN.md) | MSA 1차 선행 파일럿: Video API 선분리(`/api/video/*`) → `enshora_video` DB 분리·Eventual Consistency | R3 | Phase 1·2 구현·E2E 완료 | 조경호 |
| [005-msa-live-service](docs/changes/005-msa-live-service/PLAN.md) | MSA 1차 선행: Live API 선분리(`/api/live/*`) → DB 후분리·Eventual Consistency | R3 | [Phase 2 DB·CDC 실서버 검증 완료 · 쓰기 인계 대기](docs/changes/005-msa-live-service/REVIEW.md) | 이세훈 |
| [006-msa-admin-service](docs/changes/006-msa-admin-service/PLAN.md) | MSA 1차 선행: Admin API 선분리(`/api/admin*`) → DB 후분리·Eventual Consistency | R3 | E1 구현 및 로컬 검증 완료 · HAProxy 연동 검증 대기 | 관리자 백엔드 |
| [007-msa-user-service](docs/changes/007-msa-user-service/PLAN.md) | User API 정리 및 `enshora_user` 원본 DB 분리 | R3 | 구현 · 운영 전환 대기 | 전희정 |
| [008-crawler-user-api](docs/changes/008-crawler-user-api/PLAN.md) | 크롤러 상품·이미지 저장은 User, 방송 연결은 Live API로 전환 | R3 | 구현 · 운영 전환 대기 | 전희정 |
| [009-admin-kafka-realtime-dashboard](docs/changes/009-admin-kafka-realtime-dashboard/PLAN.md) | Admin Kafka 실시간 집계·중복 방지·5초 내 반영 | R3 | 코드·로컬 검증 완료 · 운영 검증 대기 | 관리자 백엔드·프론트엔드 |
| [010-live-write-cutover](docs/changes/010-live-write-cutover/PLAN.md) | 방송·채팅·좋아요 쓰기를 Live로 전환 (005 AC-03) | R3 | 권한 검사·HAProxy 규칙 구현 · 운영 전환 대기 | 이세훈 |
| [010-user-role-column](docs/changes/010-user-role-column/PLAN.md) | User DB의 `role` 컬럼 제거 및 인증 계약 유지 | R3 | 구현·운영 스키마 적용 완료 · 코드 배포 대기 | 전희정 |
| [011-admin-db-boundary](docs/changes/011-admin-db-boundary/PLAN.md) | Admin 목록 조회를 `enshora_admin` Kafka 조회본으로 전환 | R3 | 코드·격리 DB 검증 완료 · 운영 스냅샷·배포 대기 | 관리자 백엔드·파이프라인 |
| [012-admin-live-broadcast-create](docs/changes/012-admin-live-broadcast-create/PLAN.md) | 관리자 방송 생성 화면을 Live API에 연결 | R2 | 코드·로컬 검증 완료 · 실제 API 확인 대기 | 이자연 |
| [015-admin-pipeline-analytics](docs/changes/015-admin-pipeline-analytics/PLAN.md) | Hadoop·Spark 상태와 머신러닝 통계 화면·API, 모니터링 항목과 리포트 CRUD | R3 | [로컬 검증 · 운영 연결 대기](docs/changes/015-admin-pipeline-analytics/REVIEW.md) | 관리자 백엔드·프론트엔드 |
| [016-spark-gold-ml-ingestion](docs/changes/016-spark-gold-ml-ingestion/PLAN.md) · [회의 검토안](docs/changes/016-spark-gold-ml-ingestion/MEETING.md) · [설명 요약](docs/changes/016-spark-gold-ml-ingestion/MEETING-SUMMARY.md) | Live 종료 CDC, HDFS 보존·정리, KNU 약한 라벨, YARN 배치, Gold 매출 정의 | R3 | 테스트 방송 YARN·Admin DB·브랜치 API 1차 검증 완료 · 운영 API/화면 배포와 Jenkins 작업 대기 | 파이프라인·Live·관리자 백엔드 |
| [017-admin-channel-management](docs/changes/017-admin-channel-management/PLAN.md) · [검토](docs/changes/017-admin-channel-management/REVIEW.md) | 관리자 채널(상점) 프론트·Admin API·User DB 소개글/배너 관리 | R3 | 코드 완료 · DB/실 API 확인 대기 | 이자연 · User 백엔드 계약 공유 |
| [관리자 상품 등록 API 연동](docs/changes/issue-119-admin-product-integration/PLAN.md) | 상품 설명 저장, 관리자 권한, 방송 연결 계약 협의 | R3 | 백엔드 요청 초안 | 관리자·상품·라이브 백엔드 및 프론트 |
