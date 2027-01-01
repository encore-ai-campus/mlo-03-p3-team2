# PLAN.md — Enshora 팀 역할과 작업 절차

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
3. `R2`~`R3` 작업이면 `docs/changes/<번호>-<작업명>/PLAN.md`를 간결하게 정리해 작업자 확인·승인 후 구현하고, 완료 후 `REVIEW.md`에 검증·리뷰 결과를 짧게 남깁니다(다른 담당자 영역이나 공용 DB·인프라에 영향이 있으면 공유).
4. 구현·검증 완료 후 PR에 변경 문서 링크를 첨부하고, API·DB 계약이 바뀌었으면 [SPEC.md](SPEC.md)를 함께 갱신합니다.

개별 작업은 [변경 문서 작성 안내](docs/changes/README.md)에 따라 해당 폴더에만 기록합니다. 루트 `PLAN.md`에는 등록하지 않습니다.
