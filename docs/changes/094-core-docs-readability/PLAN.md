# 094. 핵심 기준 문서 가독성 개편 계획

- **위험도**: `R2` (저장소 핵심 기준 문서 구조 개편, 코드·운영 설정 변경 없음)
- **목적**: 최근 `main` 정합성 반영 과정에서 길어지고 문단이 뭉친 핵심 문서를 짧은 개조식·표 중심으로 재작성해 읽기와 유지보수를 쉽게 합니다.

## 대상 문서

- 루트 기준 문서: `README.md`, `INTENT.md`, `SPEC.md`, `PLAN.md`, `AGENTS.md`
- 문서 인덱스·연동표: `docs/README.md`, `docs/06-user-api-integration.md`·`docs/07-user-api-frontend-handoff.md` (`POST /api/search-events` 누락 1건 보완)

## 개편 원칙

1. **문서별 역할 분리**: `README`(60초 대문) · `INTENT`(왜/우선순위/범위) · `SPEC`(`main` vs 목표·핵심 계약) · `PLAN`(역할·절차) · `AGENTS`(개발·검증 헌법) · `docs/README`(문서 지도) 간 중복을 제거합니다.
2. **가독성·압축**: 장문 문단을 표와 1~2줄 개조식으로 바꾸고 문체를 `합니다`체로 통일합니다.
3. **사실·계약 무손실**: `main` 기준 API·DB·Kafka·인증·운영 사실과 기존 상대경로·앵커(`AGENTS.md#2-작업-위험도tier와-기록승인-기준`), 사설 IP 대역 표기 규칙(`INTENT.md`·`SPEC.md`에만 유지)을 그대로 지킵니다.

## 검증 계획

- `.github/workflows/docs-checks.yml` 사설 IP 검사 실행
- 전체 상대경로 링크·앵커 및 `git diff --check` 검사
- `gpt-6.3-astra` 읽기 전용 사실·정합성 대조 검증
