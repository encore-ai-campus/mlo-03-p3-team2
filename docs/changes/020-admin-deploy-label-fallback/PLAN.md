# 머지 후 배포 라벨 누락 보완 — PLAN

- 위험도: R3 | 담당: 이자연 | 상태: 사용자 요청 승인 · 진행
- #198의 머지 이벤트에서 GitHub Actions가 `LABELS: []`를 읽고 `jenkins/merge/198/none`을 기록한 것을 확인했다.

## 1. 목적과 범위
- 목적: 배포 라벨을 머지 전에 빠뜨리거나 머지 후 추가해도 프론트/백엔드 배포 태그가 누락되지 않게 한다.
- 워크플로는 PR 머지 완료 이벤트와 `pull_request_target.labeled` 이벤트에서 PR API로 머지 여부·현재 라벨을 확인한다.
- PR 템플릿에 `frontend`·`backend` 등 실제 GitHub 배포 라벨을 머지 전에 붙이라고 분명히 적는다.
- 기존 #198은 다시 열지 않는다. 후속 프론트 PR을 `frontend` 라벨로 병합하면 현재 main에 포함된 #198 변경도 함께 운영 빌드에 포함된다.
- 제외 범위: 운영 서버 직접 배포·HAProxy 전환, Jenkinsfile 변경, 기존 배포 태그 삭제.

## 2. 변경 계약 · 인수 조건 (AC)
- 이벤트: 머지 완료 PR은 실제 라벨에 맞는 `jenkins/merge/<PR>/<scope>` 태그를 만든다.
- 이벤트: 이미 머지된 PR에 지원 라벨이 추가되면 API로 머지 SHA를 확인해 현재 라벨 조합의 별도 배포 태그를 만든다.
- 안내: PR 템플릿은 체크박스와 GitHub 배포 라벨의 차이, 라벨을 붙일 시점을 안내한다.
- AC-01: `frontend`가 있는 머지 PR에서 프론트 Jenkins가 인식할 태그가 생성된다.
- AC-02: `none` 태그 뒤 `frontend` 라벨을 추가하면 새 `frontend` 태그가 생성된다.
- AC-03: 문서 전용 PR은 `none` 태그로 남아 배포를 시작하지 않는다.
- AC-04: 서비스 배포·DB·HAProxy 동작은 변경하지 않는다.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일: `.github/workflows/merge-labels.yml`, `.github/PULL_REQUEST_TEMPLATE.md`, 이 문서, `PLAN.md`, 완료 후 `REVIEW.md`.
- 검증: 이벤트 조건과 태그 이름 정적 확인, `git diff --check`; 실제 운영 배포는 수행하지 않는다.
- 위험 / 복구: GitHub Actions 태그 생성 조건만 바꾼다. 문제가 있으면 워크플로와 템플릿 변경을 되돌린다.

## 4. 변경 경로 기반 배포 라벨 자동화
- 사용자 요청 범위에 따라 기존 #205에서 자동 분류를 추가한다.
- frontend/, backend/user/, backend/admin/, backend/video/, backend/live/ 변경을 각 운영 Job 라벨에 대응시킨다.
- main 대상 PR 생성·갱신과 머지 때 파일을 확인한다. 머지 때 다시 계산해 라벨 작업 순서에 의존하지 않는다.
- 같은 저장소의 PR만 처리한다. 적용 후 GitHub 태그와 Jenkins Job 성공 여부를 확인한다.
- 복구는 이 변경을 되돌려 기존 수동 라벨 흐름으로 복귀한다.
