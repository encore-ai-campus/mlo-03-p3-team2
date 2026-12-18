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

def deployDomain(String domain) {
    withEnv(["DEPLOY_DOMAIN=${domain}"]) {
        withCredentials([sshUserPrivateKey(credentialsId: 'production-haproxy-ssh',
            keyFileVariable: 'DEPLOY_KEY', usernameVariable: 'DEPLOY_USER')]) {
            sh(label: "HAProxy에서 ${domain} 배포", script: '''#!/usr/bin/env bash
set +x
set -euo pipefail
[[ "$DEPLOY_USER" == deploy && "$RELEASE_SHA" =~ ^[a-f0-9]{40}$ &&
   "$RELEASE_SEQUENCE" =~ ^[1-9][0-9]{0,8}$ ]]
tar -cf - -C "$WORKSPACE/scripts" deploy.sh -C "$WORKSPACE/.deploy-work" release.tar |
    ssh -i "$DEPLOY_KEY" -o IdentitiesOnly=yes -o BatchMode=yes \\
        -o StrictHostKeyChecking=yes -o ConnectTimeout=8 "$DEPLOY_USER@192.168.0.164" \\
        'set -eu; work=$(mktemp -d); cd "$work";
        cleanup() { rm -f -- deploy.sh release.tar; cd /; rmdir -- "$work"; };
        trap cleanup EXIT; tar -xf -;
        RELEASE_SHA='"$RELEASE_SHA"' RELEASE_SEQUENCE='"$RELEASE_SEQUENCE"' bash deploy.sh '"$DEPLOY_DOMAIN"
''')
        }
    }
}

def selectRelease(String domain, String checkPr) {
    env.DEPLOY_SELECTED = 'false'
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
    python3 infra/jenkins/select_release.py "$DEPLOY_DOMAIN" --check-pr "$CHECK_PR_NUMBER" |
        python3 -c 'import json, sys
result = json.load(sys.stdin)
print("배포 대상" if result["would_deploy"] else "배포 제외")
print(json.dumps(result["labels"], ensure_ascii=False))'
else
    python3 infra/jenkins/select_release.py "$DEPLOY_DOMAIN" --previous "${LAST_SCANNED:-}" |
        python3 -c 'import json, sys
result = json.load(sys.stdin)
print(result["head"])
print(result["sha"] or "-")
print(result["number"] or "-")'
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
    env.RELEASE_SEQUENCE = sh(returnStdout: true, script: '''#!/usr/bin/env bash
set -euo pipefail
[[ $(git rev-parse --is-shallow-repository) == false ]]
if ! git rev-list --first-parent origin/main | grep -Fx "$RELEASE_SHA" >/dev/null; then
    echo '머지 커밋을 origin/main의 first-parent 이력에서 확인할 수 없습니다.' >&2
    exit 1
fi
git checkout --detach "$RELEASE_SHA" >&2
mkdir -p .deploy-work
git rev-list --count --first-parent "$RELEASE_SHA"
''').trim()
}

def notifyFailure() {
    def tail = []
    try {
        tail = currentBuild.rawBuild.getLog(15)
    } catch (err) {
        echo '콘솔 로그 권한을 확인하세요. 단계와 실패 원인으로 알림을 보냅니다.'
    }
    def header = "운영 배포 실패 | ${env.JOB_NAME} #${env.BUILD_NUMBER}\n" +
        "FAILED_STAGE: ${env.FAILED_STAGE ?: '파이프라인 초기화'}\n" +
        "원인: ${env.FAILURE_REASON ?: 'Jenkins 콘솔 확인'}\n" +
        "${env.BUILD_URL ?: ''}"
    // 끝부분을 보존하고 UTF-16 기준으로 Discord content를 제한한다.
    def redact = { value ->
        value.replaceAll(/(?i)https?:\/\/[^\s]+\/api(?:\/v[0-9]+)?\/webhooks\/[^\s]+/,
            '[웹훅 URL 숨김]')
    }
    header = redact(header).take(900).replaceFirst(/[\uD800-\uDBFF]$/, '')
    def logs = redact(tail.join('\n'))
    def separator = '\n콘솔 마지막 15줄\n'
    def budget = 2000 - header.length() - separator.length()
    if (logs.length() > budget) {
        def start = logs.length() - budget + 2
        logs = '…\n' + logs.substring(start).replaceFirst(/^[\uDC00-\uDFFF]/, '')
    }
    try {
        writeFile file: '.discord-failure.json', encoding: 'UTF-8',
            text: groovy.json.JsonOutput.toJson([
                content: header + separator + logs,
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
