# 머지 후 배포 라벨 누락 보완 — REVIEW

- 결과: 머지 완료와 PR 라벨 추가 이벤트를 처리하고, PR API에서 현재 라벨·머지 SHA·대상 브랜치·출처 저장소를 확인하도록 했다.
- 서비스 라벨이 없는 머지 PR은 `none`, 머지 후 지원 라벨이 추가된 PR은 새 서비스 태그를 만든다. 태그 push는 기존 Jenkins push 트리거 방식을 유지하며 같은 SHA 태그는 중복 생성하지 않는다.
- PR 템플릿에서 영역 체크박스와 실제 GitHub 배포 라벨을 구분하고, 운영 배포 PR에는 라벨을 병합 전에 붙이도록 안내한다.
- #198의 초기 Actions 실행은 `LABELS: []`와 `jenkins/merge/198/none`을 기록했다. 현재 원격에는 `none`과 `frontend` 태그가 모두 같은 merge SHA를 가리키지만 Jenkins 실행 결과는 확인할 수 없다.
- 검증: `git diff --check` 통과. GitHub 이벤트 재생·Jenkins 실행·운영 배포는 수행하지 않았다.
- 후속: 이번 변경을 포함한 PR을 `frontend` 라벨로 병합하면 새 배포 태그가 만들어지고, 그 PR의 main merge SHA에 포함된 #198 변경도 프론트 배포 입력에 들어간다.

## 변경 경로 자동 분류
- frontend, User, Admin, Video, Live 서비스 경로를 각각의 Jenkins 라벨에 매핑한다.
- 머지 이벤트에서 경로를 다시 확인하므로 PR 라벨 반영이 늦거나 실패해도 분류 결과로 태그 생성을 시도한다.
- 기존 서비스 라벨은 보존한다. PR에서 서비스 변경을 제거했다면 남은 라벨도 병합 전에 확인한다.
- GitHub Actions 이벤트와 Jenkins 운영 배포는 머지 후 확인한다.
