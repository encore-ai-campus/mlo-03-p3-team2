# PLAN.md — Enshora 팀 역할과 작업 절차

## 1. 팀 역할 분담

| 이름 | GitHub ID | 역할 | 주 담당 영역 |
| --- | --- | --- | --- |
| **조경호** | `naelonambul` | **총괄 · 인프라 · 트러블슈팅** *(쇼츠·다시보기 백엔드 겸직)* | 아키텍처·장애/충돌 해결, `backend/video/`(쇼츠·다시보기), `infra/`·Jenkins·DB·Kafka·ES·Mongo·Hadoop/Spark |
| **전희정** | `gmlwjd0055` | **서비스 백엔드** | `backend/user/` 핵심 회원·카탈로그·상품·장바구니·주문 API, Raw SQL·테스트 |
| **이세훈** | `hun117` | **라이브 백엔드** | `backend/live/` 방송·스튜디오 송출·실시간 채팅·미디어 API, Raw SQL·테스트 |
| **이자연** | `naturedevworks` | **기획 · 프론트엔드 · 어드민 백엔드** | `INTENT.md`·요구사항·AC 확인, `frontend/`(이용자·관리자 UI), `backend/admin/` 관리자 API, 회의록·문서 관리 |

---

## 2. 작업 진행 순서

1. [INTENT.md](INTENT.md)의 우선순위와 [SPEC.md](SPEC.md)의 현재 구현 상태를 보고 작업 항목을 정합니다.
2. [AGENTS.md 2장](AGENTS.md#2-작업-위험도tier와-기록승인-기준)에서 위험도(`R1`~`R3`)와 기록·승인 기준을 확인합니다.
3. `R2`는 작업자 확인, `R3`는 작업자 명시적 승인 후 `docs/changes/<번호>-<작업명>/PLAN.md` 기준으로 구현하고, 완료 후 `REVIEW.md`에 검증 결과를 남깁니다(다른 담당자·공용 인프라 영향 시 공유).
4. PR에 변경 문서 링크를 첨부하고, API·DB 계약이 바뀌면 [SPEC.md](SPEC.md)를 함께 갱신합니다.

개별 작업 기록은 [변경 문서 작성 안내](docs/changes/README.md)에 따라 `docs/changes/`에만 남기며, 이 파일에는 등록하지 않습니다.
