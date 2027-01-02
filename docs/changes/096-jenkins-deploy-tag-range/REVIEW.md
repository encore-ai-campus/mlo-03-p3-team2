# 096. Jenkins 연속 PR 머지 시 배포 누락 방지 — 구현·검증 리뷰

- 관련 이슈: [#428](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/428)
- 계획 문서: [PLAN.md](PLAN.md)

## 1. 운영 긴급 조치 결과 (PR #420 `video` 수동 배포)
- 운영 Jenkins(`.251:8080/job/mlo-02/job/video/`)에서 `#462` 기반 Replay(`#464`)로 `refs/tags/jenkins/merge/420/video` (`3adf59eafdb6af2276b48612311f8ffb322bc73e`) 체크아웃 배포 완료(`SUCCESS`, `mlo-02-fastapi-blue` 배포 및 HAProxy 전환, 35s).
- 운영 검증:
  - `GET https://enshora.kro.kr/api/video/health` → `{"service":"video","status":"ok","deployment_color":"blue"}`
  - `GET https://enshora.kro.kr/api/video/replays?limit=2` → `started_at`·`ended_at`·`created_at` 끝에 모두 `Z` 반영 확인.

## 2. 변경 요약
- 수정 파일:
  - [infra/jenkins/backend/Jenkinsfile](../../../infra/jenkins/backend/Jenkinsfile)
  - [infra/jenkins/frontend/Jenkinsfile](../../../infra/jenkins/frontend/Jenkinsfile)
  - [infra/jenkins/video/Jenkinsfile](../../../infra/jenkins/video/Jenkinsfile)
  - [infra/jenkins/admin/Jenkinsfile](../../../infra/jenkins/admin/Jenkinsfile)
  - [infra/jenkins/live/Jenkinsfile](../../../infra/jenkins/live/Jenkinsfile)
  - [infra/jenkins/README.md](../../../infra/jenkins/README.md)
- 핵심 변경:
  - `DEPLOY_LABEL` 환경변수 도입 및 `previousSuccessfulBuild.description`에서 `<service>-(deployed|baseline):<SHA>` 기준 커밋 탐색.
  - 기준 커밋과 `HEAD`가 같으면 `duplicate-skipped` 처리해 5개 서비스 모두 중복 웹훅 배포 방지.
  - 기준 커밋이 `HEAD`의 조상이면 `git rev-list --first-parent <기준>..HEAD` 전체에서 `refs/tags/jenkins/merge/*/*`를 검사(경량·주석 태그 모두 지원).
  - 최근(10분 이내) 미태깅 커밋이 남아 있을 때만 최대 15회(4초 간격) 재시도하고, 오래된 미태깅 커밋에는 불필요한 대기 없이 조기 종료.
  - `Switch HAProxy` / `Record Successful Deployment`에 성공 가드(`currentBuild.currentResult == 'SUCCESS'`) 적용해 실패 배포는 기준 커밋을 갱신하지 않음.
  - 5개 `Jenkinsfile` 모두 외부 파일 의존 없이 단독 실행을 유지(과거 커밋 detached Replay 호환).

## 3. 검증 결과

### 로컬 Git 시나리오 단위 테스트 (10/10 통과)
- 5개 `Jenkinsfile` 구조·임베디드 Python 일치 검사 및 `git diff --check` 통과.
- 임시 로컬 Git 저장소 + bare origin 원격 기준 10개 시나리오 통과:
  - 단일 PR 매칭, 최초 비매칭 baseline, 연속 PR(`#420` `video` → `#421` `none`), 역순 태그 도착 재시도, 오래된 미태깅 커밋 조기 종료, 복수 매칭 PR, 사후 라벨 추가, 과거 태그 detached Replay, 주석·경량 태그, 복합 라벨 오탐 방지.

### `WIN-CKH` `test-jenkins` VM(`.251:8080`, Jenkins `2.580.3`) 실환경 검증
- **Declarative Pipeline Linter** (`/pipeline-model-converter/validate`): 5개 `Jenkinsfile` 전부 `Jenkinsfile successfully validated.` 통과.
- **실제 Jenkins 2.580.3 CPS 샌드박스 E2E (10/10 통과)**:
  - `#1` 최초 PR #419(`none`) → `SUCCESS`, 배포 스킵, `video-baseline:<sha419>` 기록
  - `#2` 동일 커밋 재실행 → `SUCCESS`, `video-baseline:<sha419> duplicate-skipped`
  - `#3` 연속 머지 PR #420(`video`) → PR #421(`none`), `HEAD=#421` → `SUCCESS`, **배포 실행**, `#3 · PR #420 fix(video): 다시보기·쇼츠 응답 시각에 UTC 표시 추가`, `video-deployed:<sha421>`
  - `#4` 동일 커밋 재실행 → `SUCCESS`, `video-deployed:<sha421> duplicate-skipped`
  - `#5` PR #422(`video`) + PR #423(`none`), 배포 실패 유도 → `FAILURE`, `description` 미기록
  - `#6` 후속 PR #424(`none`) 머지 후 재실행 → `SUCCESS`, PR #422 누락 없이 **배포 실행**, `video-deployed:<sha424>`
  - `#7` PR #425(`video`) + PR #426(`backend-video`) 연속 머지 → `SUCCESS`, `#7 · PR #426 ... 외 1건`, `video-deployed:<sha426>`
  - `#8` 오래된 미태깅 커밋 + PR #427(`none`) → `SUCCESS`, 1.2초 조기 스킵(폴링 지연 없음), 앵커 유지
  - `#9` PR #428(`none`) 머지 후 PR #427 사후 `video` 라벨 추가 → `SUCCESS`, PR #427 **배포 실행**, `video-deployed:<sha428>`
  - `#10` 과거 태그 `jenkins/merge/420/video` detached Replay → `SUCCESS`, `HEAD` 폴백으로 **배포 실행**, `video-deployed:<sha420>`
- **5개 `Jenkinsfile` 개별 CPS 샌드박스 E2E (5/5 통과)**:
  - `backend`·`frontend`·`video`·`admin`·`live` 각각의 전용 잡에서 초기 `none` PR(`<svc>-baseline` 기록) → 연속 머지(`<svc>` + `none`, `HEAD=none` 시점에 `<svc>` PR 감지·배포 및 `<svc>-deployed` 기록) → 동일 `HEAD` 재실행(`duplicate-skipped`) → 타 서비스 태그 격리(`deployed=False`) 전부 `SUCCESS` 확인.
- 검증 후 임시 잡(`verify-issue-428-*`, `verify-428-*`), `/tmp/issue-428-*.git` 정리 및 `test-jenkins` VM 정상 종료 완료.

## 4. 남은 사항
- 본 PR 머지 시 자동 배포 라벨은 `none`이며, 5개 운영 Jenkins 잡이 즉시 새 `Check Label`을 실행해 `baseline`(또는 기존 `admin-deployed` 유지) 및 `duplicate-skipped` 동작을 확인합니다.
