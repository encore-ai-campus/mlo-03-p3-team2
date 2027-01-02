# 파이프라인 검사 PR 자동 실행 — PLAN

- 위험도: R2 | 담당: 이자연 | 상태: 승인 | 공유: 전희정

## 1. 목적과 범위
- 목적: 사람이 직접 실행하던 파이프라인 검사를 PR에서 자동으로 실행해, Bronze·Silver·Gold 계산 오류를 병합 전에 찾는다.
- 제외 범위: 운영 데이터 검사, 운영 배포(Jenkins) 변경, 실패 시 병합 차단 설정.

## 2. 변경 계약 · 인수 조건 (AC)
- API / DB / 화면: 없음
- AC-01: `pipeline/` 코드가 바뀐 PR에서 `check_gold.py`, `check_likes.py`, `tests/`의 테스트 5개 파일이 실행된다.
- AC-02: 하나라도 실패하거나 건너뛴 테스트가 있으면 PR 검사가 실패로 표시된다.
- AC-03: `pipeline/`의 문서(`.md`)만 바뀌면 실행하지 않는다.
- AC-04: [데이터 품질 기준](../../data-standard/06-데이터-품질-기준.md) 3장이 바뀐 실행 방법과 같다.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일: `.github/workflows/pipeline-checks.yml`, `docs/data-standard/06-데이터-품질-기준.md`, `docs/data-standard/README.md`, `pipeline/script/README.md`
- 버전: Spark 4.1.4, Java 17, Python 3.12. 운영 VM 설치 스크립트(`infra/vm-bootstrap/`)에 맞춘다.
- 검증: PR에서 검사를 실제로 실행해 결과를 확인한다.
- 위험 / 복구: 운영에는 영향이 없다. 문제가 있으면 워크플로 파일을 삭제한다.
