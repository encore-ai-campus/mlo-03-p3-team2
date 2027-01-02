# Jenkins 배포 스크립트 안내

> 이 문서는 규범이나 기준 문서가 아니라, 현재 `infra/jenkins/` 아래 서비스별 파이프라인과 전환 스크립트의 동작을 읽기 쉽게 정리한 참고 메모입니다. 코드와 내용이 다르면 항상 실제 코드가 기준입니다.

## 파일 구성

```text
infra/jenkins/
├── backend/Jenkinsfile   # user 백엔드(:8000) 블루-그린 배포 파이프라인
├── video/Jenkinsfile     # video 백엔드(:8200) 블루-그린 배포 파이프라인
├── admin/               # 관리자 API(:8100) 배포 파이프라인과 systemd 유닛
├── live/                # 라이브 API(:8000) 단일 서버 배포 파이프라인과 systemd 유닛
├── frontend/Jenkinsfile  # 프론트엔드 블루-그린 배포 파이프라인
├── switch.sh             # HAProxy 런타임 맵 전환 및 파일 반영 스크립트
└── README.md             # 이 안내 문서
```

## 1. 공통 흐름 (`backend/Jenkinsfile`, `frontend/Jenkinsfile`)

같은 저장소에서 `main`을 대상으로 열린 PR은 변경 경로에 따라 GitHub 배포 라벨을 받습니다. 머지 때 경로를 다시 계산해 수동 서비스 라벨과 합쳐 태그를 만듭니다.

- 서비스별로 `.md`·`.mdx`·`.rst` 문서와 `docs/`, `test/`, `tests/`, `__tests__/` 폴더를 자동 배포 판정에서 제외합니다. Python의 `test_*.py`·`*_test.py`·`conftest.py`와 JS·TS의 `*.test.*`·`*.spec.*`도 제외합니다.
- 예를 들어 `frontend/README.md`와 `backend/user/product/router.py`가 함께 바뀌면 `backend`만 선택합니다. 파일 이동은 이전·이후 경로를 모두 확인합니다.
- PR 갱신으로 서비스 변경이 사라지면 마지막으로 `github-actions[bot]`이 붙인 해당 라벨을 제거합니다. 머지 시에도 이런 자동 라벨은 무시합니다. 자동 라벨을 수동으로 유지하려면 제거 후 직접 다시 붙입니다.
- 문서·테스트만 변경해도 수동 서비스 라벨은 적용됩니다. 배포 대상이 없으면 `none` 태그를 남기고 Jenkins가 배포를 건너뜁니다.

| 변경 경로 | 라벨 | Jenkins 배포 대상 |
| --- | --- | --- |
| `frontend/` | `frontend` | 사용자·관리자 웹 |
| `backend/user/` | `backend` | User API |
| `backend/admin/` | `admin` | Admin API |
| `backend/video/` | `video` | Video API |
| `backend/live/` | `live` | Live API |

여러 서비스가 바뀌면 복합 태그를 사용합니다. 경로 밖 설정 변경으로 배포해야 하면 서비스 라벨을 직접 추가할 수 있습니다. 배포 완료는 머지 태그 생성과 해당 Jenkins Job의 성공으로 확인합니다.

두 파이프라인 모두 `built-in` 에이전트에서 `githubPush()` 트리거로 실행되며, Jenkins Shared Library 없이 단독으로 동작합니다.

1. **Checkout**: 작업 공간을 비운 뒤 `checkout scm`으로 최신 커밋을 받습니다.
2. **Check Label**: 직전 성공 빌드의 `description`에서 `<서비스>-deployed:<SHA>` 또는 `<서비스>-baseline:<SHA>` 기준 커밋을 찾아, `.github/workflows/merge-labels.yml`이 생성하는 `jenkins/merge/<PR>/<영역>`(`backend`, `frontend`, `video`, `admin`, `live`, 복합 태그, `none`) 태그를 `git rev-list --first-parent <기준>..HEAD` 범위에서 확인합니다.
   - 기준 커밋과 `HEAD`가 같으면 중복 실행(`duplicate-skipped`)으로 건너뜁니다.
   - 기준 커밋이 없거나 `HEAD`의 조상이 아니면(최초 적용 직후 또는 과거 태그 수동 Replay) `HEAD` 단일 커밋만 검사하며, 최초 비배포 스킵 시 `<서비스>-baseline:<HEAD>`를 기록해 직후 연속 머지부터 보호합니다.
   - 범위 내 일치 태그가 있으면 즉시 배포를 진행하고, 일치 태그가 없으면서 최근(10분 이내) 미태깅 커밋이 남아 있을 때만 최대 15회(재시도마다 4초 대기 후 `git fetch --tags --force origin`) 확인합니다.
   - 각 잡은 하이픈으로 구분한 라벨 중 자신의 이름이 있을 때 배포합니다. 예를 들어 `backend-frontend-admin`은 세 잡을 모두 실행합니다.
   - 배포 대상 태그 중 가장 최신 PR 커밋 메시지에서 제목을 추출해 빌드 표시 이름(`currentBuild.displayName`)을 `#<빌드 번호> · PR #<PR 번호> <PR 제목>`(복수 PR이면 `외 N건`)으로 설정합니다.
   - 배포와 전환(및 검증)이 모두 성공하면 마지막 `Record Successful Deployment` 단계에서 `currentBuild.description`에 `<서비스>-deployed:<HEAD>`를 기록합니다. 실패한 배포는 기록하지 않아 후속 실행에서 누락 없이 재시도됩니다.
3. **Build / Package**: 배포 아티팩트(`release.tar`)를 만듭니다.
4. **Select Target**: 현재 공개 응답의 운영 색상을 조회해 반대 슬롯(`blue` ↔ `green`)을 `env.TARGET`으로 정합니다.
5. **Deploy**: Publish Over SSH로 비활성 슬롯에 배포합니다.
6. **Switch HAProxy**: `mlo-02-haproxy`에 `switch.sh`를 전송해 트래픽을 `env.TARGET`으로 전환합니다.

## 2. 백엔드 (`backend/Jenkinsfile`)

- **패키징**: `git archive --format=tar --prefix="${env.SERVICE_DIR}/" "HEAD:backend/${env.SERVICE_DIR}" > release.tar` (기본 `SERVICE_DIR=user`; 해당 서비스 폴더만 패키징)
- **운영 색상 확인**: `https://enshora.kro.kr/api/health`(`--resolve enshora.kro.kr:443:.164`) 응답 JSON의 `deployment_color`
- **환경변수 주입**: Jenkins의 `enshora-backend-env`에서 `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `AUTH_SECRET_KEY`, `KAFKA_BOOTSTRAP_SERVERS`를 확인합니다. User 워커의 유효 DB 이름은 `enshora_user`여야 합니다.
- **방송 조회본 워커**: 슬롯별 배포에서 User API 확인 후 유닛을 설치합니다. 운영 DB 보정과 재생 조건 확인을 완료한 뒤 각 서버에 `/srv/fastapi/broadcast-sync-ready`를 만들면 이후 배포부터 워커를 활성화·재시작합니다. 양쪽 슬롯에 차례로 배포한 뒤 서비스 상태와 Kafka 그룹 지연을 확인합니다. 중단할 때는 두 서버에서 준비 파일을 제거하고 `systemctl disable --now enshora-user-broadcast-sync.service`를 실행합니다.
- **원격 설치 (`mlo-02-fastapi-${TARGET}`)**:
  - `${APP_ROOT}/releases/deploy.XXXXXXXX`(기본 `/srv/fastapi`)에 압축을 풀고 `${SERVICE_DIR}/.env`의 `DEPLOYMENT_COLOR`만 대상 색상으로 덮어씁니다.
  - `enshora-backend.service`(`user.main:app`, 포트 `8000`)의 `User=` 설정 계정(미지정·`root`이면 `nobody`로 폴백)으로 서비스별 `.venv` 생성 및 `${SERVICE_DIR}/requirements.txt` 설치 후 소유권을 `root:root`로 맞추고 `${APP_ROOT}/current` 심볼릭 링크 교체 및 서비스를 재시작합니다.
  - `http://127.0.0.1:8000/health` 응답(`--retry 10 --retry-delay 2`)의 `status == "ok"` 및 `deployment_color == ${TARGET}`을 확인하고, 이어서 `http://127.0.0.1:8000/api/categories`가 HTTP 200 JSON 배열을 반환하는지(MariaDB 연결·스키마 정상 여부)까지 통과해야 HAProxy 전환으로 넘어갑니다.
  - Jenkins 작업 공간과 원격 임시 디렉터리의 `.env`, `release.tar`는 종료 시 삭제합니다.

## 3. 영상 백엔드 (`video/Jenkinsfile`)

- **트리거 라벨**: `jenkins/merge/<PR>/video` 또는 `video`를 포함하는 복합 태그에서 실행합니다.
- **패키징**: `HEAD:backend/video`만 아카이브해 `/srv/fastapi-video/releases/`에 배포합니다.
- **환경변수 주입**: Jenkins `Secret file`(`enshora-video-env`)에서 필수 키 6개(`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `KAFKA_BOOTSTRAP_SERVERS`)를 검사합니다.
- **검증 및 전환**: `enshora-video.service`(포트 `8200`) 재시작 후 `http://127.0.0.1:8200/health`(`service == "video"`, `deployment_color == ${TARGET}`)와 `GET /api/video/clips?limit=1` 통과, 이어서 `enshora-video-broadcast-sync.service` 설치·활성화·`is-active` 검증을 통과하면 `bash switch.sh video ${TARGET}`으로 `/etc/haproxy/deploy-maps/video.map`을 전환합니다.
- **최초 배포**: 활성 `video` 슬롯 응답이 없으면 자동으로 `blue` 슬롯을 대상으로 선택합니다.

## 4. 관리자 백엔드 (`admin/Jenkinsfile`)

- **배포 서버** — FastAPI Blue·Green 양쪽에 전용 `enshora-admin` 시스템 계정과 `/srv/fastapi-admin/releases` 경로를 준비하고 [관리자 systemd 유닛](admin/enshora-admin.service)을 등록합니다. 관리자 API의 `8100` 포트는 HAProxy에서 접근할 수 있어야 합니다.
- **HAProxy** — 설정을 반영하기 전에 `/etc/haproxy/deploy-maps/admin.map` 파일을 `active blue`로 준비합니다. 파일의 소유권과 쓰기 권한은 기존 `video.map`을 따릅니다. `haproxy -c -f /etc/haproxy/haproxy.cfg`를 통과한 뒤 설정을 적용합니다.
- **Jenkins** — Secret file `enshora-admin-env`에 `ADMIN_DATABASE_URL`, `ADMIN_AUTH_SECRET_KEY`, `ADMIN_SIGNUP_KEY`를 등록합니다. 두 배포 슬롯에서 같은 값을 사용합니다. `infra/jenkins/admin/Jenkinsfile`을 실행하는 잡을 만들고 `admin` 머지 라벨로 배포합니다.
- **전환 전후 확인** — 대상 슬롯에서 관리자 DB 연결과 목록 초기 적재, 헬스 응답, 인증 없는 조회의 `401`을 확인합니다. HAProxy 전환 뒤에는 기본·관리자 호스트의 `/api/admin/health`와 이용자 `/api/health`를 확인합니다.
- **중복 이벤트 방지 · 범위 검사** — 모든 서비스와 동일하게 성공 배포 커밋을 `admin-deployed:<SHA>`로 기록해 중복 실행을 건너뛰고, 연속 PR 머지 시 `<기준>..HEAD` 범위 태그를 모두 검사합니다. 실패한 배포는 기록하지 않아 재시도할 수 있습니다.

## 5. 라이브 백엔드 (`live/Jenkinsfile`)

`mediamtx-01`(`.173`) 한 대에 배포하므로 Blue/Green과 `switch.sh`를 사용하지 않습니다. `backend/live/` 변경 시 자동 부여되는 `live` 라벨(또는 수동 추가한 `live` 라벨)로 실행합니다.

- **배포** — 새 릴리스를 설치하고 API, 상품 동기화, 녹화 업로더 서비스를 재시작합니다. 헬스, 방송 목록, 두 서비스의 실행을 확인하고 실패하면 직전 릴리스로 되돌립니다. MediaMTX는 재시작하지 않습니다.
- **서버 준비** — Python 3.14, `enshora-live` 시스템 계정, `/srv/fastapi-live/releases`를 만들고 `live/`의 systemd 유닛 3개를 등록·`enable`합니다. 녹화 업로더는 `ffmpeg`, `mediamtx` 계정 소유의 `/var/lib/mediamtx`, `MINIO_ACCESS_KEY`·`MINIO_SECRET_KEY`를 적은 `/etc/enshora-live-recorder.env`가 필요합니다.
- **Jenkins 준비** — SSH 키 `enshora-live-ssh`와 Secret file `enshora-live-env`를 `mlo-02` 폴더 자격 증명에 등록합니다. Jenkins 관리자가 `.173`을 SSH 서버로 등록하면 다른 서비스처럼 `sshPublisher`로 바꿀 수 있습니다. 필수 키는 `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `AUTH_SECRET_KEY`, `USER_API_BASE_URL`, `ADMIN_API_BASE_URL`, `KAFKA_BOOTSTRAP_SERVERS`입니다. API 주소는 각각 `https://enshora.kro.kr/api`, `https://enshora.kro.kr/api/admin`으로 지정합니다.
- **HAProxy** — Live 쓰기를 켠 뒤 설정을 반영합니다. `/api/live/*` 전체를 Live로 보내고 User의 기존 방송 쓰기 경로는 410으로 막습니다.

## 6. 프론트엔드 (`frontend/Jenkinsfile`)

- **빌드·패키징**: `cd frontend && npm ci && npm run build && tar -C dist -cf ../release.tar .`
- **운영 색상 확인**: `https://enshora.kro.kr/`(`--resolve enshora.kro.kr:443:.164`) 응답 헤더의 `x-deployment-color`
- **원격 설치 (`mlo-02-nginx-${TARGET}`)**: `release.tar`를 풀어 `rsync -r --chmod=D755,F644 dist/ /var/www/html/`로 반영하고 임시 파일을 정리합니다.

## 7. HAProxy 전환 (`switch.sh`)

```bash
bash switch.sh <backend|frontend|video|admin> <blue|green>
```

1. Python 3 Unix 소켓으로 `/run/haproxy/admin.sock`에 `set map /etc/haproxy/deploy-maps/<domain>.map active <color>` 명령을 보내 즉시 라우팅을 바꿉니다.
2. `sed -i`로 `/etc/haproxy/deploy-maps/<domain>.map` 파일의 `active` 항목도 같은 색상으로 갱신해 HAProxy 재시작 후에도 유지되도록 합니다.
