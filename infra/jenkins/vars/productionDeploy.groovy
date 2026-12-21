def trackedStage(String name, Closure body) {
    env.FAILED_STAGE = name
    try {
        body()
        env.FAILED_STAGE = ''
    } catch (err) {
        env.FAILURE_REASON = err.toString().take(350)
        throw err
    }
}

def publicColor(String domain) {
    def color = withEnv(["DEPLOY_DOMAIN=${domain}"]) {
        sh(returnStdout: true, script: '''#!/usr/bin/env bash
set -euo pipefail
url=https://enshora.kro.kr
if [[ "$DEPLOY_DOMAIN" == backend ]]; then url+=/api/health; else url+=/; fi
curl -fsS --noproxy '*' --max-time 10 --retry 2 --resolve enshora.kro.kr:443:192.168.0.164 \\
    -H 'Cache-Control: no-cache' -D .deploy-work/headers -o .deploy-work/body "$url"
if [[ "$DEPLOY_DOMAIN" == backend ]]; then
    python3 -c 'import json; print(json.load(open(".deploy-work/body"))["deployment_color"])'
else
    awk 'tolower($1) == "x-deployment-color:" {print $2}' .deploy-work/headers
fi
''').trim()
    }
    if (!(color in ['blue', 'green'])) {
        error('공개 응답에서 운영 슬롯을 확인할 수 없습니다.')
    }
    return color
}

def publish(String server, String script, String args, String id, boolean includeEnv = false) {
    def files = ".deploy-work/${script}"
    if (script == 'node.sh') { files += ',.deploy-work/release.tar' }
    if (includeEnv) { files += ',.deploy-work/.env' }
    echo "SSH ${server} / ${script} ${args}"
    sshPublisher(failOnError: true, publishers: [sshPublisherDesc(
        configName: server, verbose: true,
        transfers: [sshTransfer(
            sourceFiles: files, flatten: true, remoteDirectory: id,
            execCommand: """set -eu
cd
cd "${id}" || { echo "SSH 전송 경로 확인 실패: ${id}" >&2; exit 1; }
test -s "${script}" || { echo "SSH 전송 파일 확인 실패: ${script}" >&2; exit 1; }
trap 'rm -f -- ${script} release.tar .env; cd; rmdir -- "${id}"' EXIT
bash ${script} ${args}
""", execTimeout: 1200000
        )]
    )])
    if (currentBuild.currentResult != 'SUCCESS') { error("SSH 배포 실패 (${server})") }
}

def prepareBackendEnv() {
    withCredentials([file(credentialsId: 'enshora-backend-env', variable: 'BACKEND_ENV_FILE')]) {
        sh(label: '백엔드 환경변수 파일 검증 및 준비', script: '''#!/usr/bin/env bash
set +x
set -euo pipefail
test -s "$BACKEND_ENV_FILE" || { echo 'enshora-backend-env 파일이 비어 있습니다.' >&2; exit 1; }
python3 - "$BACKEND_ENV_FILE" <<'PY'
import sys

required = (
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
    "AUTH_SECRET_KEY",
    "ADMIN_SIGNUP_KEY",
)
values = {}
with open(sys.argv[1], "r", encoding="utf-8-sig") as f:
    for raw in f:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        values[key] = val

missing = [k for k in required if not values.get(k)]
if missing:
    sys.exit("필수 환경변수 누락 또는 빈 값: " + ", ".join(missing))
PY
umask 077
mkdir -p .deploy-work
tr -d '\\r' < "$BACKEND_ENV_FILE" > .deploy-work/.env
''')
    }
}

def deployDomain(String domain) {
    def sha = env.RELEASE_SHA
    if (!(domain in ['frontend', 'backend']) || !(sha ==~ /[a-f0-9]{40}/) ||
            !(env.BUILD_NUMBER ==~ /[1-9][0-9]*/)) {
        error('배포 식별자 오류')
    }
    def frontend = domain == 'frontend'
    def service = frontend ? 'nginx' : 'fastapi'
    def id = "${domain}-${env.BUILD_NUMBER}-${sha}"
    def digest = sha
    if (frontend) {
        digest = sh(returnStdout: true, script: '''#!/usr/bin/env bash
set -euo pipefail
tar -xOf .deploy-work/release.tar ./index.html | sha256sum | cut -d' ' -f1
''').trim()
        if (!(digest ==~ /[0-9a-f]{64}/)) { error('HTML 해시 오류') }
    }
    def active = publicColor(domain)
    def target = active == 'blue' ? 'green' : 'blue'
    def proxy = { phase, from, to ->
        publish('mlo-02-haproxy', 'proxy.sh', "${phase} ${from} ${to} ${digest} ${id} ${domain}", id)
    }
    def install = { color ->
        publish("mlo-02-${service}-${color}", 'node.sh', "${color} ${digest} ${id}", id, !frontend)
    }

    // 백엔드 배포는 HAProxy 전환 전에 Jenkins Secret file(.env)을 먼저 검증한다.
    try {
        if (!frontend) { prepareBackendEnv() }
        // 대기 서버를 먼저 갱신하고, 전환을 검증한 뒤 이전 서버를 동기화한다.
        proxy('prepare', active, target)
        install(target)
        proxy('switch', active, target)
        proxy('prepare', target, active)
        install(active)
        if (frontend) { proxy('finish', target, active) }
    } finally {
        if (!frontend) {
            sh(returnStatus: true, script: 'rm -f -- .deploy-work/.env')
        }
    }
}

def selectRelease(String domain, String checkPr) {
    env.DEPLOY_SELECTED = 'false'
    env.DEPLOY_DOMAIN = domain
    def previous = currentBuild.previousSuccessfulBuild?.description ?: ''
    def cursor = previous.tokenize(' ')
    def hasCursor = cursor.size() >= 2 && cursor[0] == 'main-scan' &&
        (cursor[1] ==~ /[0-9a-f]{40}/)
    def lastCommit = hasCursor ? cursor[1] : ''
    checkPr = checkPr?.trim() ?: ''
    if (checkPr && !(checkPr ==~ /[1-9][0-9]{0,9}/)) {
        error('CHECK_PR에는 PR 번호만 입력하세요.')
    }
    def result
    withEnv(["DEPLOY_DOMAIN=${domain}", "LAST_SCANNED=${lastCommit}", "CHECK_PR_NUMBER=${checkPr}"]) {
        result = sh(returnStdout: true, encoding: 'UTF-8', script: '''#!/usr/bin/env bash
set -euo pipefail
export PYTHONIOENCODING=utf-8
if [[ -n "${CHECK_PR_NUMBER:-}" ]]; then
    python3 infra/jenkins/select_release.py "$DEPLOY_DOMAIN" --check-pr "$CHECK_PR_NUMBER"
else
    python3 infra/jenkins/select_release.py "$DEPLOY_DOMAIN" --previous "${LAST_SCANNED:-}"
fi
''').trim()
    }
    def fields = result.readLines()
    if (checkPr) {
        env.SCAN_THROUGH = lastCommit
        echo "PR #${checkPr} ${domain}: ${fields[0]} (검증 모드), 라벨 ${fields[1]}"
        return
    }
    if (fields.size() != 3 || !(fields[0] ==~ /[0-9a-f]{40}/) ||
        !(fields[1] ==~ /-|[0-9a-f]{40}/) || !(fields[2] ==~ /-|[1-9][0-9]*/)) {
        error('GitHub PR 확인 결과의 커밋 형식이 올바르지 않습니다.')
    }
    env.SCAN_THROUGH = fields[0]
    if (fields[1] == '-') {
        echo lastCommit ? "${domain} 배포 대상으로 새로 머지된 PR이 없습니다." :
            '첫 실행 기준 커밋을 기록합니다. 기존 커밋은 배포하지 않습니다.'
        return
    }
    env.RELEASE_SHA = fields[1]
    env.DEPLOY_SELECTED = 'true'
    env.RELEASE_PR = fields[2]
    echo "PR #${env.RELEASE_PR} ${domain} 배포 대상: ${env.RELEASE_SHA}"
}

def recordScan() {
    if (env.SCAN_THROUGH) {
        currentBuild.description = "main-scan ${env.SCAN_THROUGH}" +
            (env.RELEASE_PR ? " PR #${env.RELEASE_PR}" : '')
    }
}

def prepareRelease() {
    sh(script: '''#!/usr/bin/env bash
set -euo pipefail
[[ $(git rev-parse --is-shallow-repository) == false ]]
if ! git rev-list --first-parent origin/main | grep -Fx "$RELEASE_SHA" >/dev/null; then
    echo '머지 커밋을 origin/main의 first-parent 이력에서 확인할 수 없습니다.' >&2
    exit 1
fi
git checkout --detach "$RELEASE_SHA" >&2
mkdir -p .deploy-work
git show "origin/main:infra/jenkins/$DEPLOY_DOMAIN/node.sh" > .deploy-work/node.sh
git show origin/main:infra/jenkins/runtime.sh > .deploy-work/proxy.sh
git show "origin/main:infra/jenkins/proxy.sh" >> .deploy-work/proxy.sh
''')
}

def notifyFailure() {
    def header = "운영 배포 실패 | ${env.JOB_NAME} #${env.BUILD_NUMBER}\n" +
        "FAILED_STAGE: ${env.FAILED_STAGE ?: '파이프라인 초기화'}\n" +
        "원인: ${env.FAILURE_REASON ?: 'Jenkins 콘솔 확인'}\n" +
        "${env.BUILD_URL ?: ''}"
    def redact = { value ->
        value.replaceAll(/(?i)https?:\/\/[^\s]+\/api(?:\/v[0-9]+)?\/webhooks\/[^\s]+/,
            '[웹훅 URL 숨김]')
    }
    header = redact(header).take(900).replaceFirst(/[\uD800-\uDBFF]$/, '')
    try {
        writeFile file: '.discord-failure.json', encoding: 'UTF-8',
            text: groovy.json.JsonOutput.toJson([
                content: header,
                allowed_mentions: [parse: []]
            ])
        withCredentials([string(credentialsId: 'production-deploy-discord',
            variable: 'DISCORD_WEBHOOK_URL')]) {
            def result = sh(label: 'Discord 실패 알림', returnStatus: true,
                script: '''#!/usr/bin/env bash
set +x
set -euo pipefail
trap 'rm -f -- .discord-failure.json' EXIT
[[ "$DISCORD_WEBHOOK_URL" =~ ^https://discord\\.com/api(/v[0-9]+)?/webhooks/[0-9]+/[a-zA-Z0-9_-]+$ ]]
printf 'url = "%s"\\n' "$DISCORD_WEBHOOK_URL" |
    curl --config - --fail --silent --connect-timeout 5 --max-time 15 \\
        --output /dev/null --header 'Content-Type: application/json' \\
        --data-binary @.discord-failure.json
''')
            if (result != 0) {
                echo "Discord 알림 전송 실패 (종료 코드 ${result})"
            }
        }
    } catch (err) {
        echo 'Discord 알림 설정과 Jenkins 작업 공간을 확인하세요.'
    } finally {
        sh(returnStatus: true, script: 'rm -f -- .discord-failure.json')
    }
}
