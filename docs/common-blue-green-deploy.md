# 공통 운영 배포

| 파일 | 역할 |
|---|---|
| `infra/jenkins/frontend/Jenkinsfile` | `frontend` 라벨 머지, 앱 검사·빌드, 정적 파일 패키징 |
| `infra/jenkins/backend/Jenkinsfile` | `backend` 라벨 머지, 백엔드 소스 패키징 |
| `infra/jenkins/vars/productionDeploy.groovy` | 잡별 조회 기준 기록, 커밋 검증, SSH 배포, Discord 실패 알림 |
| `infra/jenkins/select_release.py` | main 커밋과 머지 이벤트 태그를 대조해 배포 영역 확인 |
| `scripts/deploy.sh` | HAProxy 호스트에서 실행하는 5단계 배포와 대상 노드의 릴리스 설치·정리 |

기존 GitHub push 트리거는 main 변경을 확인하면 두 Jenkins 잡을 시작할 수 있습니다. 각 잡은 마지막 성공 빌드의 `main-scan`과 현재 main 사이에서 해당 라벨로 머지된 최신 PR을 찾습니다. GitHub Actions의 Record deployment labels가 main PR 종료 이벤트에서 머지 여부와 backend, frontend 라벨을 확인하고 해당 커밋에 경량 태그 `jenkins/merge/<PR 번호>/<backend|frontend|backend-frontend|none>`를 기록합니다. 기존 PR은 #33까지의 머지 시점 배포 라벨을 legacy_merges.json에서 읽습니다. Jenkins는 Git ls-remote로 조회합니다. 해당 PR이 없으면 빌드와 배포 단계를 건너뜁니다. 성공한 경우에만 조회 범위를 기록하므로 오류가 나면 같은 범위를 다시 확인할 수 있습니다. 첫 실행은 현재 main을 기준으로 기록합니다.

Jenkins가 공개 HTTPS 응답의 색상을 확인하고 HAProxy에서 맵과 대조합니다. 대기 노드로 직접 전송한 후 HAProxy에서 헬스체크와 트래픽 전환을 수행합니다. 프론트는 전환 후 이전 노드도 동기화합니다. HAProxy에서 서비스 노드로 SSH 접속하지 않습니다.

같은 영역은 Jenkins의 `disableConcurrentBuilds()`로 직렬화합니다. 각 HAProxy 호출마다 공용 잠금을 최대 20분 기다리고 맵을 재검증합니다. 노드 전송 중에는 잠금이 해제되므로 배포 중 수동 전환이나 별도 잡 실행을 피합니다. 순번은 main의 first-parent 이력으로 계산합니다. 오래된 순번과 완료된 순번은 설치 전에 오류로 중단합니다. 프론트 단독 운영 상태에서 동일 순번과 SHA로 재시도하면 이전 슬롯 동기화를 재개합니다.

로컬 모의 테스트는 Bash와 GNU 도구가 있는 환경에서 저장소 루트에서 `python -m pytest tests/infra/test_deploy.py -q`로 실행합니다.

## HAProxy 설정 스니펫

운영 TLS 프런트엔드와 기존 타임아웃, ACL, 리다이렉트 설정을 보존하면서 아래 설정을 병합합니다. 이 예시는 `/api`와 `/api/` 하위 요청의 경로를 유지해 FastAPI로 직접 보냅니다. 프론트와 API 맵은 서로 독립입니다. IP는 첨부본 기준입니다.

```haproxy
# 기존 global 블록 안에 추가
stats socket /run/haproxy/admin.sock user root group haproxy-deploy mode 660 level admin

# 기존 HTTPS frontend 안의 TLS bind 뒤에 병합
acl is_api path -i /api
acl is_api path_beg -i /api/
use_backend backend_blue if is_api { str(active),map(/etc/haproxy/deploy-maps/backend.map) -m str blue }
use_backend backend_green if is_api { str(active),map(/etc/haproxy/deploy-maps/backend.map) -m str green }
use_backend frontend_blue if !is_api { str(active),map(/etc/haproxy/deploy-maps/frontend.map) -m str blue }
use_backend frontend_green if !is_api { str(active),map(/etc/haproxy/deploy-maps/frontend.map) -m str green }
use_backend frontend_blue_only if !is_api { str(active),map(/etc/haproxy/deploy-maps/frontend.map) -m str blue_only }
use_backend frontend_green_only if !is_api { str(active),map(/etc/haproxy/deploy-maps/frontend.map) -m str green_only }
default_backend deploy_route_unavailable

backend backend_blue
    mode http
    option httpchk GET /api/health
    http-check expect status 200
    server blue 192.168.0.167:8000 check inter 2s fall 2 rise 2

backend backend_green
    mode http
    option httpchk GET /api/health
    http-check expect status 200
    server green 192.168.0.168:8000 check inter 2s fall 2 rise 2

backend frontend_blue
    mode http
    http-response set-header X-Deployment-Color %[srv_name]
    server blue 192.168.0.165:80 track frontend_blue_only/blue
    server green 192.168.0.166:80 backup track frontend_green_only/green

backend frontend_green
    mode http
    http-response set-header X-Deployment-Color %[srv_name]
    server green 192.168.0.166:80 track frontend_green_only/green
    server blue 192.168.0.165:80 backup track frontend_blue_only/blue

backend frontend_blue_only
    mode http
    option httpchk
    http-check send meth GET uri / ver HTTP/1.1 hdr Host enshora.kro.kr
    http-check expect status 200
    http-response set-header X-Deployment-Color blue
    server blue 192.168.0.165:80 check inter 2s fall 2 rise 2

backend frontend_green_only
    mode http
    option httpchk
    http-check send meth GET uri / ver HTTP/1.1 hdr Host enshora.kro.kr
    http-check expect status 200
    http-response set-header X-Deployment-Color green
    server green 192.168.0.166:80 check inter 2s fall 2 rise 2

backend deploy_route_unavailable
    mode http
    http-request deny deny_status 503
```

두 맵 파일을 각각 실제 활성 색상으로 초기화합니다. 아래는 활성 Blue이고 배포 기록이 없는 경우입니다. 이미 배포한 커밋을 확정할 수 있다면 해당 SHA와 `git rev-list --count --first-parent SHA` 결과로 초기화합니다. 프론트 두 슬롯의 버전이 다르면 `active blue_only`로 시작하고 공통 배포로 버전을 맞춥니다.

```text
active blue
# 0 0000000000000000000000000000000000000000
```

Runtime API 전환 뒤 공개 HTTPS를 검증하고, 성공한 색상을 맵 파일에 원자적으로 기록합니다. 공개 검증이 실패하면 직전 색상으로 되돌립니다. 프로세스 강제 종료 직후 런타임과 파일이 다르면 다음 배포가 중단됩니다. 이 경우 담당자가 두 슬롯의 공개·직접 상태를 확인하고 `show map`과 맵 파일을 일치시킵니다. 수동 reload와 라우팅 변경도 배포와 같은 잠금 파일 `/var/lib/enshora-deploy/deploy.lock`을 사용합니다. [HAProxy Runtime API](https://www.haproxy.com/documentation/haproxy-runtime-api/)

프론트 맵의 `blue`와 `green`은 해당 색상을 주 서버로 지정하며, 반대쪽은 `backup` 서버로 연결합니다. HAProxy가 주 서버의 장애를 감지하면 신규 요청을 대기 서버로 보내고, 주 서버가 복구되면 이후 신규 요청을 다시 주 서버로 보냅니다. 맵에는 설정된 주 서버가 남고 `X-Deployment-Color`에는 실제 응답한 슬롯이 표시됩니다. `blue_only`와 `green_only`는 릴리스 교체 중 해당 슬롯만 라우팅합니다. 두 프론트 백엔드에 서버 고정 쿠키나 강제 지속성을 추가하면 이 동작에 영향을 줍니다. [HAProxy 설정 매뉴얼](https://docs.haproxy.org/2.8/configuration.html#5.2-backup)

## 사전 권한과 설정 체크리스트

- [ ] **HAProxy** — 기존 접속 계정에 관리 소켓 접근 권한과 `/etc/haproxy/deploy-maps/`, `/var/lib/enshora-deploy/` 쓰기 권한이 필요합니다. socat, curl, Python 3와 각 노드의 Bash, GNU coreutils/findutils/tar, flock을 확인합니다.
- [ ] **서비스 노드** — 백엔드 호스트명은 첨부본의 `fastapi-01`, `fastapi-02`를 사용합니다. 프론트는 `nginx-01`, `nginx-02`로 가정했으므로 실제 `hostname -s`와 대조합니다. `/srv/fastapi/releases` 또는 `/var/www/enshora/releases`와 각 루트에 배포 계정의 쓰기 권한을 설정합니다. 첫 전환 전 기존 서비스도 해당 루트의 `releases/` 아래로 이관해 `current` 심볼릭 링크로 기동합니다. 기존 수동 Uvicorn 프로세스 이관은 최초 운영 설정 작업으로 수행합니다.
- [ ] **FastAPI** — Python 3.14와 venv, 의존성 설치 경로를 준비합니다. `/srv/fastapi/.env`는 앱 서비스 계정에게 읽기 권한을 주고 서비스 노드에 보관합니다. HAProxy에서 8000번 포트에 연결할 수 있게 합니다. 아래 systemd 유닛을 관리자 소유로 설치·활성화하고 슬롯별 색상을 설정합니다. `systemctl` 경로는 실제 경로와 sudoers 양쪽에서 일치시킵니다.
- [ ] **NGINX** — 포트 80에서 `server_name enshora.kro.kr`, `root /var/www/enshora/current;`를 설정합니다. SPA가 필요하면 `location / { try_files $uri $uri/ /index.html; }`를 구성합니다. 해시 기반 정적 파일의 경로가 빌드 간 바뀌는 앱은 HTML 전환 이후에도 이전 파일 요청을 처리하도록 공유 자산 저장소 또는 CDN에서 이전 해시 파일을 유지합니다. 현재 테스트 HTML은 단일 파일입니다.
- [ ] **Jenkins 실행 노드** — 두 잡은 현재 Jenkins에서 실행 가능한 내장 노드의 기본 `built-in` 라벨을 사용합니다. 노드에 Bash, Git, Python 3.10 이상, curl, GNU tar와 프로젝트에 맞는 Node.js/npm이 필요합니다. GitHub 공개 API와 enshora.kro.kr(192.168.0.164)에 HTTPS로 연결할 수 있어야 합니다. Git, GitHub, Declarative Pipeline, Pipeline: Groovy Libraries, Credentials Binding, Timestamper 플러그인을 사용합니다.
- [ ] **Jenkins Publish Over SSH** — 백엔드 #42와 프론트엔드 #63 성공 로그 기준으로 `mlo-02-haproxy`, `mlo-02-fastapi-blue`, `mlo-02-fastapi-green`, `mlo-02-nginx-blue`, `mlo-02-nginx-green`을 사용합니다. Remote Directory는 로그인 홈 기준이며 원격 명령을 허용합니다. 등록명이 바뀌면 공유 라이브러리의 publishStep을 갱신합니다. 별도 SSH 계정이나 서버 간 키가 필요하지 않습니다.
- [ ] **Jenkins Discord 자격증명** — 두 잡에서 `production-deploy-discord`(Secret text)를 사용할 수 있는지 확인합니다. 알림은 마지막 15줄을 포함하며 Discord `content` 2,000자 이내에서 로그의 뒤쪽을 보존합니다. [Discord Webhook 문서](https://docs.discord.com/developers/resources/webhook#execute-webhook)
- [ ] **콘솔 로그 접근** — Jenkins 관리자가 신뢰된 운영 파이프라인에서 `RunWrapper.getRawBuild`와 `Run.getLog(int)`의 사용을 검토합니다. 샌드박스 승인 범위가 넓으면 해당 로그 읽기를 신뢰된 공유 라이브러리로 옮깁니다. 로그 권한이 없으면 단계와 실패 원인만 전송합니다.

## 기존 Jenkins 잡 연결

1. 배포 파일이 `main`에 반영된 후 Jenkins에서 양쪽 잡이 볼 수 있는 **Global Untrusted Pipeline Libraries** 또는 공통 상위 폴더의 **Pipeline Libraries**에 라이브러리를 등록합니다. 이름은 `enshora-deploy`, Default version은 `main`, Retrieval method는 **Modern SCM → Git**, 저장소는 이 프로젝트입니다. **Library Path**는 `infra/jenkins`입니다. 필요한 경우 두 잡의 범위에 Git 읽기 자격증명을 지정합니다. 라이브러리는 두 Jenkinsfile의 `@Library` 선언으로 불러옵니다. [Jenkins Shared Libraries](https://www.jenkins.io/doc/book/pipeline/shared-libraries/)
2. 기존 Frontend와 Backend 폴더 안의 실제 **Pipeline 잡**에서 **Configure → Pipeline → Definition → Pipeline script from SCM**을 선택합니다. SCM은 Git, 저장소는 이 프로젝트, Branch Specifier는 `*/main`, Remote name은 `origin`을 사용합니다. 전체 커밋 이력이 필요하므로 Shallow clone을 끕니다. 두 잡에 아래 Script Path를 각각 지정합니다. [Jenkins Pipeline SCM 설정](https://www.jenkins.io/doc/book/pipeline/getting-started/#in-scm)

   | 기존 잡 | Script Path |
   |---|---|
   | Frontend | `infra/jenkins/frontend/Jenkinsfile` |
   | Backend | `infra/jenkins/backend/Jenkinsfile` |

3. **GitHub hook trigger for GITScm polling**을 두 잡에 유지하고, 이전 cron 및 주기 polling은 끕니다. GitHub에 이미 연결된 **Push events** 웹훅의 /github-webhook/ 수신 경로를 사용합니다. 두 잡을 각 한 번 실행해 현재 main의 커밋을 main-scan으로 기록합니다. 첫 실행은 기존 릴리스를 배포하지 않습니다. 새 PR 머지를 받기 전에 두 잡의 첫 실행과 기준 커밋 기록을 확인합니다. [Jenkins GitHub 플러그인](https://plugins.jenkins.io/github/#github-hook-trigger-for-gitscm-polling)
4. 두 잡에서 **Build with Parameters → CHECK_PR**에 이미 머지된 번호를 넣어 검증합니다. PR #18은 프론트만, PR #16은 백엔드만, PR #20은 두 영역이 배포 대상으로 표시돼야 합니다. 이 모드는 SSH를 실행하지 않고 main-scan을 유지합니다. 실제 GitHub push로는 두 잡이 실행될 수 있으며 배포 대상인 쪽만 배포를 진행합니다.
5. Actions의 contents 쓰기 권한과 태그 생성 권한을 확인합니다. jenkins/merge/* 태그를 임의로 수정하지 않습니다. 기본 Merge pull request 또는 번호가 붙은 squash 머지를 사용합니다. Rebase와 일반 push는 메시지만으로 구분할 수 없어 태그가 늦으면 놓칠 수 있습니다. 머지 태그가 2분 안에 없으면 잡이 실패합니다. Actions 기록 작업을 재실행한 뒤 CHECK_PR을 비우고 잡을 다시 실행합니다. CHECK_PR은 배포 라벨만 표시합니다.

### FastAPI systemd 유닛 예시

```ini
[Unit]
Description=Enshora FastAPI
After=network.target

[Service]
User=enshora-app
Group=enshora-app
WorkingDirectory=/srv/fastapi/current
Environment=DEPLOYMENT_COLOR=blue
ExecStart=/srv/fastapi/current/.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=on-failure
TimeoutStopSec=20

[Install]
WantedBy=multi-user.target
```

Green 노드에서는 `DEPLOYMENT_COLOR=green`을 설정합니다. root로 접속하면 기존 systemd 서비스 사용자로 venv와 패키지를 설치하므로 runuser와 root 이외의 서비스 사용자가 필요합니다. 일반 계정으로 접속하면 아래 예시의 deploy를 실제 접속 계정으로 바꿔 FastAPI 노드에만 적용합니다. 일상 배포에서 HAProxy reload나 NGINX 재시작은 필요하지 않습니다.

```sudoers
deploy ALL=(root) NOPASSWD: /usr/bin/systemctl restart enshora-backend.service
```

## 전환과 복구

1. 스테이징에서 `haproxy -c -f /etc/haproxy/haproxy.cfg`와 `nginx -t`를 실행합니다. 양쪽 슬롯의 직접 응답과 공개 HTTPS를 확인한 뒤 기존 잡 두 개를 새 Script Path로 전환합니다.
2. 두 라벨을 붙인 스테이징 PR에서 두 잡이 같은 머지 SHA를 사용하고, 두 번째 잡이 HAProxy 잠금 획득 로그를 찍은 뒤 STEP 1을 시작하는지 확인합니다. HTTP 503을 주는 대기 슬롯으로 실패를 재현해 10회 시도, 활성 맵 유지, Jenkins 실패 단계와 Discord 알림을 확인합니다.
3. 프론트는 STEP 2에서 대기 슬롯을 장애조치 대상에서 빼고, STEP 4에서 새 슬롯으로 단독 전환합니다. STEP 5에서 이전 슬롯의 요청과 연결이 끝나면 같은 아티팩트를 설치합니다. 이전 슬롯의 HTTP 200과 HTML 해시, 양쪽 HAProxy 상태를 확인한 뒤에만 자동 장애조치를 켭니다. 동기화 도중 실패하면 새 슬롯의 단독 운영을 유지합니다. 동일 커밋 웹훅을 재전송하면 STEP 5부터 다시 실행합니다.
4. 스테이징에서 프론트 배포 후 주 NGINX의 장애를 재현합니다. 공개 요청이 대기 슬롯의 색상 헤더와 동일 HTML을 반환하는지 확인합니다. 주 NGINX를 복구해 신규 요청이 원래 주 슬롯으로 돌아오는지도 확인합니다. 자동 장애조치가 이미 동작 중인 상태에서 배포를 시작하면, 설정상 주 슬롯과 공개 응답 슬롯이 달라 배포가 중단됩니다.
5. 백엔드는 새 슬롯으로 전환 후 이전 슬롯을 직전 릴리스로 보존합니다. 두 영역 모두 이전 슬롯에서 현재 링크가 가리키는 릴리스를 제외한 7일 초과 릴리스를 정리합니다. 백엔드 수동 롤백은 담당자가 잠금을 잡고 이전 슬롯 응답을 확인한 뒤 `set map <맵 경로> active <이전 색상>`으로 전환합니다. 공개 HTTPS를 검증하고 디스크 맵의 색상도 원자적으로 갱신합니다. 맵 주석의 마지막 처리 순번과 SHA는 유지합니다.
