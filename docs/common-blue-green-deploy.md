# 웹훅 기반 블루그린 배포

## 실행 순서

1. GitHub Push 웹훅이 Jenkins 두 잡을 실행한다. 같은 저장소의 PR이 main에 머지되면 GitHub Actions도 pull_request.closed 이벤트를 처리한다.
2. Record deployment labels가 기본 GITHUB_TOKEN으로 머지 커밋에 `jenkins/merge/<PR 번호>/<영역>` 태그를 만든다. 영역은 backend, frontend, backend-frontend, none 중 하나다. Actions에 contents 쓰기와 태그 생성 권한이 필요하다.
3. Jenkins는 마지막 성공 기록 main-scan 이후의 태그를 Git으로 읽는다. #36까지의 배포 라벨은 legacy_merges.json에 보관한다. 첫 실행에서는 기준 커밋만 저장한다. Jenkins에 개인 GitHub 토큰은 필요 없다.
4. 영역별 최신 대상 커밋을 패키징한다. 대기 서버 설치와 검증을 거쳐 트래픽을 전환하고 이전 운영 서버도 갱신한다. 전환 실패 시 기존 운영 색상으로 복구를 시도한다. 전환이 끝난 뒤 동기화에 실패하면 새 운영 색상을 유지한다.

## 설정

- Jenkins 공유 라이브러리 enshora-deploy는 main의 infra/jenkins를 사용한다. 두 잡은 전체 이력을 checkout하고 각각 infra/jenkins/backend/Jenkinsfile과 infra/jenkins/frontend/Jenkinsfile을 사용한다. 기존 GitHub hook trigger for GITScm polling을 유지한다.
- Publish Over SSH는 로그인 홈 기준으로 mlo-02-haproxy, mlo-02-fastapi-blue/green, mlo-02-nginx-blue/green에 직접 전송한다. 마지막 성공 빌드인 backend #26과 frontend #63의 운영 경로를 사용한다.
- HAProxy는 Python 3로 /run/haproxy/admin.sock에 연결해 각 영역의 /etc/haproxy/deploy-maps/{backend,frontend}.map에서 active 값을 확인한다. 백엔드는 backend_blue와 backend_green, 프론트는 frontend_blue와 frontend_green 및 각 단독 운영용 _only 백엔드를 사용한다. Jenkins가 공통 runtime.sh와 공통 proxy.sh를 합쳐 Publish Over SSH로 전송한다. FastAPI는 /srv/fastapi/current 링크와 기존 enshora-backend.service, Python 3.14, runuser가 필요하다. NGINX는 /var/www/html과 rsync를 사용한다.
- 신규 서버 설치나 유닛 변경은 하지 않는다. 백엔드 배포는 Jenkins `mlo-02` 폴더의 `Secret file` 자격증명(`enshora-backend-env`)을 Fail-Fast로 검증(`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `AUTH_SECRET_KEY`, `ADMIN_SIGNUP_KEY`)한 뒤 `.env`를 전송해 적용하고 노드 색상(`DEPLOYMENT_COLOR`)만 갱신한다. 전송·작업공간의 임시 `.env`는 배포 직후 삭제한다. 이전 릴리스를 자동 삭제하지 않으므로 디스크 사용량을 확인한다.
- 실패 알림은 별도 production-deploy-discord 자격증명을 사용한다. Jenkins 콘솔 원문은 전송하지 않는다.

## 검증과 복구

- CHECK_PR=27로 백엔드 대상, 프론트 제외를 확인한다. 이 모드는 SSH 배포를 하지 않는다.
- 기본 머지 또는 PR 번호가 붙은 squash 머지를 사용한다. 태그가 늦으면 최대 5분 기다린다. 누락 시 Actions 기록 작업을 재실행하고 CHECK_PR을 비워 Jenkins를 다시 실행한다. 포크 PR은 자동 태그 대상에서 제외되고 rebase 머지는 늦게 도착한 태그를 놓칠 수 있다.
- 모의 테스트는 Bash와 GNU 도구가 설치된 환경에서 `python -m pytest tests/infra -q`로 실행한다.
