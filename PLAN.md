# PLAN.md — Enshora 진행 로드맵 및 팀 과제 인덱스

> **이 문서의 역할**: 현재 팀이 해결해야 할 **활성 과제와 우선순위 목차**를 한눈에 보는 인덱스입니다.
>
> - **상세 구현 계획(`PLAN.md`) 위치**: 실제 코드 수정 전 작성하는 파일별 실행 계획은 머지 충돌을 막기 위해 **[docs/changes/<번호>-<작업명>/PLAN.md](docs/changes/README.md)** 에 개별 작성합니다.
> - **작업 흐름**: 아래 표에서 과제를 고른 뒤 → `docs/changes/<번호>-<작업명>/` 폴더를 만들고 → `INTENT.md` → `SPEC.md` → `PLAN.md` 순으로 작성·승인받고 코드를 수정합니다.

---

## 1. 팀 역할 분담

| 역할 | 인원 | 주 담당 영역 |
| --- | :---: | --- |
| **총괄 · 인프라 · 테크리드** | 1명 | 아키텍처·`SPEC.md` 기술 리뷰, `infra/`·Jenkins·DB·Kafka·ES·Mongo·Hadoop/Spark, 배포 승인 |
| **백엔드 개발** | 2명 | `backend/user/`·`admin/`·`video/`·`live/` 구현, 프론트↔백엔드 API 연동, Raw SQL·테스트 |
| **기획** | 1명 | `INTENT.md` 작성, 화면·기능 요구사항 정리, 인수 조건(AC) 확인, 회의록·문서 관리 |

---

## 2. 팀 해결 과제 (프론트엔드 ↔ 백엔드 `v2` 연동)

[SPEC.md 5절](SPEC.md#5-프론트엔드--백엔드-v2-계약-불일치-목록-팀-해결-과제)에서 확인된 계약 불일치 과제입니다. **쉬운 연동 과제(`T-01`, `T-04`)부터 시작해 `INTENT → SPEC → PLAN` 흐름을 익히는 것을 권장합니다.**

| 과제 ID | 과제명 | 권장 담당 | 위험도 | 상태 | 핵심 목표 |
| :---: | --- | --- | :---: | :---: | --- |
| **T-01** | 홈 라이브 방송 목록 API 연동 일치 | 백엔드 + 기획 | `R2` | 대기 | 프론트 `GET /api/live/broadcasts`를 `v2` `GET /api/broadcasts?type=live` 계약과 맞추고 오류/빈 상태 구분 |
| **T-04** | 장바구니 · 주문 API 프론트 연동 | 백엔드 + 총괄 | `R3` | 대기 | 브라우저 로컬 상태(`useShop.js`)를 `backend/user/commerce/`(`/api/cart*`, `/api/orders`)와 연결 |
| **T-05** | 숏클립 API 계약 확정 및 `video` 서비스 전환 | 백엔드 + 기획 | `R2` | 대기 | `/api/temp/shorts` 대신 `broadcasts(clip)` 또는 `backend/video/`(`:8200`) 기준 계약 확정·연동 |
| **T-06** | 관리자 인증(`admin:8100`) 구현 및 연동 | 백엔드 + 총괄 | `R3` | 대기 | `backend/admin/`에 관리자 로그인·가입·세션 API 구현 및 HAProxy 라우팅 연결 |
| **T-02** | 실시간 채팅 프로토콜 확정 및 연동 | 백엔드 + 총괄 | `R3` | 대기 | `user` REST 채팅 유지 vs `live` WebSocket 실시간 채팅 결정 후 프론트·백엔드 일치 |
| **T-03** | 스튜디오 송출 · MediaMTX(`live:8000`) 연동 | 총괄 + 백엔드 | `R3` | 대기 | 방송 생성·세션 라이프사이클 확정 및 `backend/live/` + MediaMTX(WHIP/WHEP) 연동 |

---

## 3. 아키텍처 · 인프라 중기 마일스톤 (총괄 주도)

| 마일스톤 | 위험도 | 상태 | 내용 |
| --- | :---: | :---: | --- |
| **M-01** 권한 정책 확정 | `R3` | 대기 | 상품 쓰기(`POST/PUT /api/products`)·스튜디오 세션 인증/권한 정책 확정 |
| **M-02** `v2` 기준 4개 논리 DB 분리 설계 | `R3` | 대기 | 레거시(`v1`)가 아닌 현재 `v2` 16테이블을 기준으로 `enshora_user`/`admin`/`video`/`live` 분리 명세 작성 |
| **M-03** 검색 Elasticsearch 전환 | `R3` | 대기 | `pipeline/logstash/` 대체용 ES Python 컨슈머 구현 및 상품·방송 검색 연동 |
| **M-04** Hadoop · Spark 데이터 파이프라인 | `R3` | 대기 | VM 구축 및 관리자 대시보드(5초 이내 지연) 집계 파이프라인 연결 |

---

## 4. 활성 변경 기록 (`docs/changes/`)

진행 중이거나 완료된 변경 폴더를 아래에 추가합니다. 작성법과 템플릿은 [docs/changes/README.md](docs/changes/README.md)를 참고하세요.

| 변경 폴더 | 과제 ID | 위험도 | 상태 | 담당 |
| --- | :---: | :---: | :---: | --- |
| *(첫 과제 시작 시 `001-broadcast-list-api/` 추가)* | `T-01` | `R2` | 예정 | — |
