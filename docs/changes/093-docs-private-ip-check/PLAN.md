# 문서 사설 IP 중복 표기 정리 및 PR/푸시 자동 검사 — PLAN

- 위험도: R2 | 담당: 조경호 | 상태: 완료 | 공유: 팀 전체

## 1. 목적과 범위
- 목적: 문서(`.md`·`.mdx`·`.rst`) 변경을 푸시·PR·머지할 때 자동 검사가 없어 사설 IP 앞 세 옥텟이 반복 기재되는 문제를 해결한다.
- 기준: 대역 표기(`/24`)는 [INTENT.md](../../../INTENT.md)와 [SPEC.md](../../../SPEC.md)에만 두고, 나머지 문서에서는 마지막 옥텟(`.8`, `.14`, `.164`, `.161 ~ .200`) 표기로 통일한다.
- 제외 범위: 애플리케이션 코드·환경변수 예시(`.env.example`)·인프라 스크립트(`infra/vm-bootstrap/*.sh`, `*.ps1`, `inventory.json`), 아키텍처 다이어그램 파일.

## 2. 변경 계약 · 인수 조건 (AC)
- API / DB / 화면: 없음
- AC-01: `.github/workflows/docs-checks.yml`이 문서(`**/*.md`, `**/*.mdx`, `**/*.rst`) 변경이 포함된 `push`·`pull_request` 및 수동 실행(`workflow_dispatch`)에서 자동 실행된다.
- AC-02: `INTENT.md`와 `SPEC.md`의 대역 CIDR 표기를 제외한 모든 문서에서 사설 IP 앞 세 옥텟이 발견되면 파일 경로와 줄번호를 출력하고 실패(exit 1)한다.
- AC-03: `INTENT.md`와 `SPEC.md`에도 개별 호스트 전체 IP가 들어가면 실패한다.
- AC-04: 기존 문서 32개 파일의 중복 IP를 마지막 옥텟 표기로 정리해 전체 검사를 통과(0건)한다.
- AC-05: [AGENTS.md](../../../AGENTS.md) 6장에 문서 IP 표기 규칙을 한 줄 추가한다.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일: `.github/workflows/docs-checks.yml`, `AGENTS.md`, 기존 중복 IP 포함 문서 32개, `docs/changes/093-docs-private-ip-check/PLAN.md` · `REVIEW.md`
- 검증: 워크플로의 검사 스크립트를 로컬에서 전체 문서 대상으로 실행(0건 통과) 및 위반 케이스 단위 검증.
- 위험 / 복구: 운영 서비스·배포에는 영향이 없다. 문제가 있으면 `.github/workflows/docs-checks.yml`을 삭제한다.
