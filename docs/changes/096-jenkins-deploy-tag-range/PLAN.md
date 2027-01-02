# 096. Jenkins 연속 PR 머지 시 배포 누락 방지 (`Check Label` 범위 검사)

- 관련 이슈: [#428](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/428)
- 등급: **R3** (Jenkins 배포 파이프라인 변경)

## 배경 및 문제
- 5개 서비스 `Jenkinsfile`(`backend`, `frontend`, `video`, `admin`, `live`)의 `Check Label` 단계가 `git tag --points-at HEAD`로 **`HEAD` 단일 커밋의 태그만** 검사합니다.
- 배포 라벨이 붙은 PR 직후 후속 PR이 머지되면 Jenkins가 후속 PR 시점의 `main`을 체크아웃하면서 앞 PR의 `jenkins/merge/<PR>/<scope>` 태그를 놓치고 `SUCCESS`로 종료합니다(PR #420 `video`, PR #422 `backend` 실사례 발생).
- `admin`을 제외한 4개 서비스는 같은 커밋에 대한 `main` 푸시·태그 푸시 중복 실행 방지 로직도 없습니다.

## 변경 계획
- **앵커 커밋 추적**: 5개 `Jenkinsfile` 모두 배포 성공 시 `Record Successful Deployment` 단계에서 `currentBuild.description`에 `<service>-deployed:<HEAD_SHA>`를 기록합니다(`admin`의 기존 `admin-deployed:<sha>` 형식과 호환).
- **최초 기준선(baseline)**: 기존 성공 빌드에 `<service>-deployed:` 또는 `<service>-baseline:` 기록이 없으면 `HEAD`만 검사하되, 비배포 태그로 정상 스킵 시 `<service>-baseline:<HEAD_SHA>`를 남겨 직후 연속 머지부터 보호합니다.
- **범위 태그 검사**: 이전 앵커 커밋이 `HEAD`의 조상이면 `git rev-list --first-parent <anchor>..HEAD` 범위 전체의 `jenkins/merge/*/*` 태그를 확인합니다.
  - 같은 커밋(`anchor == HEAD`)이면 중복 실행을 건너뜁니다.
  - 앵커가 `HEAD`의 조상이 아니면(과거 태그 수동 Replay 등) `HEAD` 단일 커밋 검사로 폴백합니다.
  - 범위 내 일치 태그가 발견되면 즉시 배포를 진행하고, 미일치 시 최근(10분 이내) 미태깅 커밋이 남아 있을 때만 최대 15회(4초 간격) 재시도합니다.
- **빌드 표시 이름**: 범위 내 일치한 가장 최신 PR의 커밋 메시지에서 제목을 추출해 `#<빌드번호> · PR #<PR번호> <제목>`(복수 PR이면 `외 N건`)으로 표시합니다.
- **문서 갱신**: [infra/jenkins/README.md](../../../infra/jenkins/README.md)에 범위 태그 검사 및 중복 배포 방지 동작을 반영합니다.

## 호환성 · 롤백 절차
- **호환성**: 기존 `jenkins/merge/<PR>/<scope>` 태그 규칙과 `admin-deployed:<sha>` 형식을 그대로 유지합니다. Jenkins CPS 샌드박스에서 이미 허용된 API(`currentBuild.previousSuccessfulBuild`, `description`, `sh`)만 사용합니다.
- **롤백**: 문제가 발생하면 본 PR을 `git revert`해 기존 `HEAD` 단일 태그 검사로 즉시 복귀할 수 있으며, 미배포 PR은 기존과 동일하게 태그 지정 Replay로 수동 배포할 수 있습니다.

## 검증 계획
- 로컬 단위 테스트(임시 Git 저장소): 단일 PR, 연속 PR(`video`→`none`), 태그 역순 도착(재시도), 오래된 미태깅 커밋 조기 종료, 중복 커밋 스킵, 과거 커밋 Replay, 복수 PR 일괄 배포, 실패 후 미기록 재배포 시나리오 검증.
- `WIN-CKH`의 `test-jenkins`(`.251:8080`, 운영과 동일한 Jenkins `2.580.3`)에서 실제 Pipeline 잡(CPS 샌드박스)으로 연속 머지·중복 스킵·Replay 시나리오 E2E 실행 검증.
