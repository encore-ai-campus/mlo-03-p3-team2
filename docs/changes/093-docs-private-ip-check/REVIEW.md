# 문서 사설 IP 중복 표기 정리 및 PR/푸시 자동 검사 — REVIEW

## 1. 검증 결과
- `.github/workflows/docs-checks.yml` YAML 문법 검사(`yaml.safe_load`): 통과
- 워크플로 내장 Python 검사 스크립트 로컬 실행: 전체 추적 문서 320개 + 신규 `093` 문서(`PLAN.md`·`REVIEW.md`) **위반 0건 통과**
  - `INTENT.md`·`SPEC.md`의 대역 CIDR 표기만 예외 허용 확인
- 엣지 케이스 단위 검증(6/6 통과):
  - `INTENT.md`·`SPEC.md`의 대역 CIDR 표기 → 통과
  - `INTENT.md` 내 개별 호스트 전체 IP → 실패
  - 일반 문서 내 대역 CIDR, 개별 호스트 전체 IP, 끝 점 없는 3옥텟 단독 표기 → 실패
- `git diff --check`: 공백·구문 오류 없음, 깨진 상대 링크 없음
- 미실행 항목: GitHub Actions 원격 실행은 로컬 브랜치 상태이므로 PR 푸시 후 자동 확인 예정

## 2. 리뷰 · 보완 내역
- 기존 32개 문서의 중복 사설 IP(122줄·144건)를 마지막 옥텟(`.8`, `.14`, `.164`, `.161 ~ .200`, `.180:9092` 등) 표기로 정리했다.
- 끝 점 없는 3옥텟 단독 표기까지 탐지하도록 `.github/workflows/docs-checks.yml` 정규식을 보강했다.
- 감사에서 지적된 `docs/03-shorts-media-collection.md`의 ASCII 아키텍처 다이어그램 정렬을 보정하고, `infra/monitoring/minio/README.md`·`infra/vm-bootstrap/README.md`의 축약 URL 예시 옆에 실행 시 대역 접두어 입력 안내를 덧붙였다.
- [AGENTS.md](../../../AGENTS.md) 6장에 문서 마지막 옥텟 표기 규칙과 자동 검사 워크플로 안내를 추가했다.

## 3. 남은 과제 · 공유 사항
- 공유: 팀 전체. 앞으로 문서(`.md`·`.mdx`·`.rst`) 작성 시 사설 IP는 마지막 옥텟만 표기한다.
- 실행 예시(`infra/vm-bootstrap/README.md`, `docs/10-passive-ids-pipeline.md` 등)의 IP 인자는 실제 실행 시 [SPEC.md](../../../SPEC.md) 대역 접두어를 붙여 사용한다.
- 아키텍처 다이어그램(`docs/images/system-architecture.excalidraw`·`.svg`)은 이번 범위에서 제외했으며 필요 시 별도 정리한다.
