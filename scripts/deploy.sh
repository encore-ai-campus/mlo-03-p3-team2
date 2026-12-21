#!/usr/bin/env bash
set -Eeuo pipefail
umask 022

step=초기화
fail() { printf '배포 실패 [%s] %s\n' "$step" "$*" >&2; exit 1; }
trap 'fail "명령 실패 (줄 ${LINENO}, 종료 코드 $?)"' ERR
banner() { step=$1; printf '\n=== [STEP %s] === %s\n' "$1" "$2"; }

domain=${1:-}
case "$domain" in backend|frontend) ;; *) fail '사용법: ./deploy.sh backend|frontend';; esac

atomic_link() {
    local root=$1 release=$2 temporary
    temporary=$(mktemp -d "$root/.link.XXXXXXXX")
    ln -s -- "$release" "$temporary/current"
    mv -Tf -- "$temporary/current" "$root/current"
    rmdir -- "$temporary"
}

# 각 노드에서 동일한 스크립트로 아티팩트를 설치하거나 오래된 릴리스를 정리한다.
if [[ ${2:-} == install || ${2:-} == prune ]]; then
    action=$2 color=${3:-} sha=${4:-}
    case "$domain:$color" in
        backend:blue) host=fastapi-01 ;;
        backend:green) host=fastapi-02 ;;
        frontend:blue) host=nginx-01 ;;
        frontend:green) host=nginx-02 ;;
        *) fail '알 수 없는 배포 슬롯' ;;
    esac
    [[ $(hostname -s) == "$host" ]] || fail "SSH 대상 호스트 이름 불일치 (예상 $host)"
    [[ "$sha" =~ ^[a-f0-9]{40}$ ]] || fail '커밋 SHA 형식 오류'
    if [[ "$domain" == backend ]]; then root=/srv/fastapi; else root=/var/www/enshora; fi
    [[ -d "$root/releases" && ! -L "$root/releases" && ! -L "$root" ]] ||
        fail "릴리스 디렉터리를 확인하세요 ($root/releases)"
    [[ ! -e "$root/current" || -L "$root/current" ]] ||
        fail "current가 심볼릭 링크여야 합니다 ($root/current)"
    exec 8>"$root/.deploy.lock"
    flock -n 8 || fail '이 노드에서 다른 배포가 진행 중입니다'

    if [[ "$action" == prune ]]; then
        step='이전 슬롯 정리'
        current=$(readlink -e -- "$root/current")
        [[ "$current" == "$root/releases/"* && -d "$current" ]] || fail '현재 릴리스 경로 오류'
        find "$root/releases" -mindepth 1 -maxdepth 1 -type d -name 'release-*' \
            -mtime +7 ! -path "$current" -exec rm -rf -- {} +
        exit 0
    fi

    [[ "$action" == install ]] || fail '알 수 없는 노드 작업'
    step='대기 슬롯 설치'
    # 직전 릴리스 디렉터리는 교체 후에도 정리 유예 기간을 보장한다.
    if [[ -L "$root/current" ]]; then
        current=$(readlink -e -- "$root/current")
        [[ "$current" == "$root/releases/"* && -d "$current" ]] || fail '현재 릴리스 경로 오류'
        touch -- "$current"
    fi
    release=$(mktemp -d "$root/releases/release-$sha.XXXXXXXX")
    chmod 0755 "$release"
    tar -xf release.tar -C "$release" --no-same-owner --no-same-permissions
    if [[ "$domain" == backend ]]; then
        [[ -f "$release/requirements.txt" && -f "$root/.env" ]] ||
            fail 'requirements.txt 또는 공용 .env 파일을 확인하세요'
        # root SSH 세션에서도 패키지 빌드는 기존 서비스 사용자로 실행한다.
        builder=()
        if (( EUID == 0 )); then
            user=$(systemctl show -p User --value enshora-backend.service)
            [[ -n "$user" && $(id -u "$user") != 0 ]] || fail '서비스 사용자 설정을 확인하세요'
            install -d -o "$user" -m 0755 "$release/.venv"
            builder=(runuser -u "$user" --)
        fi
        cd "$release"
        "${builder[@]}" /usr/bin/python3.14 -m venv "$release/.venv"
        "${builder[@]}" "$release/.venv/bin/python" -m pip install --disable-pip-version-check --no-input \
            -r "$release/requirements.txt"
        ln -s -- "$root/.env" "$release/.env"
        atomic_link "$root" "$release"
        restart=(/usr/bin/systemctl restart enshora-backend.service)
        if (( EUID == 0 )); then "${restart[@]}"; else sudo -n "${restart[@]}"; fi
        systemctl is-active --quiet enshora-backend.service
    else
        [[ -s "$release/index.html" ]] || fail 'index.html이 비어 있습니다'
        systemctl is-active --quiet nginx
        atomic_link "$root" "$release"
    fi
    exit 0
fi

sha=${RELEASE_SHA:-}
sequence=${RELEASE_SEQUENCE:-}
[[ "$sha" =~ ^[a-f0-9]{40}$ && "$sequence" =~ ^[1-9][0-9]{0,8}$ ]] ||
    fail 'RELEASE_SHA와 RELEASE_SEQUENCE가 필요합니다'
phase=${2:-}
expected=${3:-}
expected_hash=${4:-}
[[ "$expected" == blue || "$expected" == green ]] || fail '예상 운영 슬롯 누락'
if [[ "$domain" == frontend ]]; then
    [[ "$expected_hash" =~ ^[0-9a-f]{64}$ ]] || fail 'HTML 해시 오류'
fi

socket=/run/haproxy/admin.sock
map=/etc/haproxy/deploy-maps/$domain.map
public_host=enshora.kro.kr
proxy_ip=192.168.0.164
if [[ "$domain" == backend ]]; then
    blue_ip=192.168.0.167; green_ip=192.168.0.168; health_path=/api/health; port=8000
else
    blue_ip=192.168.0.165; green_ip=192.168.0.166; health_path=/; port=80
fi

exec 9>/var/lib/enshora-deploy/deploy.lock
printf 'HAProxy 공용 잠금 대기 (최대 20분)\n'
flock -w 1200 9 || fail 'HAProxy 공용 잠금을 20분 안에 얻지 못했습니다'
printf 'HAProxy 공용 잠금 획득\n'
work=$(mktemp -d)
rollback=0

runtime() { printf '%s\n' "$1" | timeout 8 socat -T 5 - "UNIX-CONNECT:$socket"; }

runtime_route() {
    runtime "show map $map" | awk -v domain="$domain" '
        $2 == "active" && ($3 ~ /^(blue|green)$/ ||
            (domain == "frontend" && $3 ~ /^(blue|green)_only$/)) { route = $3; count++ }
        END { if (count != 1) exit 1; print route }
    '
}

set_route() {
    local response
    response=$(runtime "set map $map active $1") || return 1
    [[ -z "${response//[[:space:]]/}" && $(runtime_route) == "$1" ]]
}

cleanup() {
    local result=$?
    trap - EXIT
    if (( rollback )) && [[ $(cat -- "$map") == "$disk" ]]; then
        if set_route "$route"; then
            printf 'HAProxy 라우팅 복구: %s\n' "$route" >&2
        else
            printf 'HAProxy 라우팅 복구 실패. 런타임 맵과 디스크 맵을 확인하세요.\n' >&2
        fi
    fi
    if [[ -n "${map_tmp:-}" ]]; then rm -f -- "$map_tmp"; fi
    rm -f -- "$work/headers" "$work/body"
    rmdir -- "$work"
    exit "$result"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

slot_stats() {
    runtime 'show stat' | awk -F, -v domain="$domain" -v color="$1" -v primary="${2:-}" '
        NR == 1 {
            sub(/^# /, "", $1)
            for (i = 1; i <= NF; i++) field[$i] = i
        }
        $1 == (domain "_" color (domain == "frontend" ? "_only" : "")) && $2 == "BACKEND" {
            if (primary == "") status = $(field["status"])
            queued += $(field["qcur"])
            sessions += $(field["scur"])
        }
        domain == "frontend" && $1 ~ /^frontend_(blue|green)$/ {
            if ($2 == color) {
                if ($1 == "frontend_" primary) status = $(field["status"])
                queued += $(field["qcur"])
                sessions += $(field["scur"])
                seen[$1, $2]++
            }
            if ($2 == "BACKEND") {
                queued += $(field["qcur"])
                seen[$1, $2]++
            }
        }
        END {
            if (!field["status"] || !field["qcur"] || !field["scur"] || status == "") exit 1
            if (domain == "frontend" &&
                (seen["frontend_blue", color] != 1 || seen["frontend_green", color] != 1 ||
                seen["frontend_blue", "BACKEND"] != 1 || seen["frontend_green", "BACKEND"] != 1))
                exit 1
            print status, queued + 0, sessions + 0
        }
    '
}

wait_idle() {
    local color=$1 state attempt
    for ((attempt=1; attempt<=60; attempt++)); do
        state=$(slot_stats "$color") || return 1
        [[ "$state" == *' 0 0' ]] && return 0
        sleep 2
    done
    fail "$color 슬롯에 연결 또는 대기 요청이 남아 있습니다"
}

wait_up() {
    local color=$1 primary=${2:-} state attempt
    for ((attempt=1; attempt<=10; attempt++)); do
        state=$(slot_stats "$color" "$primary") || return 1
        [[ "$state" == 'UP '* ]] && return 0
        if (( attempt < 10 )); then sleep 2; fi
    done
    fail "$color 슬롯의 HAProxy 상태가 UP이 아닙니다 ($state)"
}

probe() {
    local color=$1 url=$2 scope=$3 expected_hash=${4:-} attempt actual
    local -a options=(-H "Host: $public_host" -H 'Cache-Control: no-cache')
    if [[ "$scope" == public ]]; then
        options+=(--resolve "$public_host:443:$proxy_ip")
    fi
    for ((attempt=1; attempt<=10; attempt++)); do
        if ! status=$(curl --silent --show-error --noproxy '*' --connect-timeout 3 \
            --max-time 5 "${options[@]}" -D "$work/headers" -o "$work/body" -w '%{http_code}' \
            "$url"); then
            status=${status:-000}
            printf '헬스체크 %s %s %s/10 HTTP %s (연결 실패)\n' \
                "$scope" "$color" "$attempt" "$status"
        else
            printf '헬스체크 %s %s %s/10 HTTP %s\n' "$scope" "$color" "$attempt" "$status"
            if [[ "$status" == 200 ]]; then
                if [[ "$domain" == backend ]]; then
                    if python3 -c 'import json, sys
with open(sys.argv[1]) as f:
    result = json.load(f)
sys.exit(result.get("status") != "ok" or result.get("deployment_color") != sys.argv[2])
' "$work/body" "$color" 2>/dev/null; then return 0; fi
                else
                    actual=$(sha256sum "$work/body") || return 1
                    if [[ -z "$expected_hash" || "${actual%% *}" == "$expected_hash" ]] &&
                        { [[ "$scope" == direct ]] || grep -qiE \
                            "^x-deployment-color: $color"$'\r?$' "$work/headers"; }; then
                        return 0
                    fi
                fi
            fi
        fi
        if (( attempt < 10 )); then sleep 2; fi
    done
    fail "$scope $color 헬스체크 실패 (마지막 HTTP $status, 응답 색상/내용 조건 포함)"
}

commit_route() {
    local next=$1 number=$2 commit=$3 color=$4 hash=${5:-}
    [[ $(runtime_route) == "$route" && $(cat -- "$map") == "$disk" ]] ||
        fail '배포 중 HAProxy 런타임 또는 디스크 맵이 바뀌었습니다'
    map_tmp=$(mktemp "$map.XXXXXXXX")
    chmod 0644 "$map_tmp"
    printf 'active %s\n# %s %s\n' "$next" "$number" "$commit" > "$map_tmp"
    rollback=1
    set_route "$next" || fail "HAProxy 전환 실패 ($next)"
    probe "$color" "$public_url" public "$hash"
    mv -Tf -- "$map_tmp" "$map"
    rollback=0
    route=$next
    disk=$(cat -- "$map")
}

banner 1 'HAProxy 활성 슬롯 확인'
route=$(runtime_route)
active=${route%_only}
disk=$(cat -- "$map")
if [[ ! "$disk" =~ ^active\ ((blue|green)(_only)?)$'\n'#\ ([0-9]{1,9})\ ([a-f0-9]{40})$ ]]; then
    fail '맵 파일 형식이 올바르지 않습니다'
fi
disk_route=${BASH_REMATCH[1]} deployed_sequence=${BASH_REMATCH[4]} deployed_sha=${BASH_REMATCH[5]}
[[ "$route" == "$disk_route" ]] || fail '런타임과 디스크의 활성 슬롯이 다릅니다'
[[ "$deployed_sequence" =~ ^(0|[1-9][0-9]*)$ ]] || fail '맵의 배포 순번 형식 오류'
if (( sequence == deployed_sequence )) && [[ "$deployed_sha" != "$sha" ]]; then
    fail '같은 배포 순번에 다른 커밋이 기록되어 있습니다'
fi
[[ "$active" == "$expected" ]] || fail '운영 슬롯 변경 또는 장애조치 감지'
(( sequence >= deployed_sequence )) || fail '이전 배포 순번입니다'
target=green target_ip=$green_ip
if [[ "$active" == green ]]; then target=blue; target_ip=$blue_ip; fi
public_url="https://$public_host$health_path"
[[ $(slot_stats "$active") == 'UP '* ]] || fail "$active 슬롯 상태 오류"

# Jenkins가 각 노드로 직접 전송하므로 매 호출에서 맵과 공개 응답을 재검증한다.
case "$phase" in
    prepare)
        if (( sequence == deployed_sequence )); then
            [[ "$domain" == frontend && "$route" == "${active}_only" ]] ||
                fail '이미 완료한 배포입니다'
            banner 5 '이전 슬롯 동기화 재개'
            probe "$active" "$public_url" public "$expected_hash"
        else
            probe "$active" "$public_url" public
            banner 2 '대기 슬롯 격리'
            if [[ "$domain" == frontend && "$route" == "$active" ]]; then
                commit_route "${active}_only" "$deployed_sequence" "$deployed_sha" "$active"
            fi
        fi
        wait_idle "$target"
        ;;
    switch|finish)
        if [[ "$domain" == frontend ]]; then
            [[ "$route" == "${active}_only" ]] || fail '단독 운영 슬롯이 아닙니다'
        fi
        if [[ "$phase" == switch && "$sequence" == "$deployed_sequence" ]]; then
            [[ "$domain" == frontend ]] || fail '이미 완료한 배포입니다'
            probe "$active" "$public_url" public "$expected_hash"
            exit 0
        fi
        if [[ "$phase" == finish ]]; then
            [[ "$domain" == frontend && "$sequence" == "$deployed_sequence" ]] ||
                fail '동기화 대상 불일치'
            banner 5 '이전 슬롯 동기화 확인'
            probe "$target" "http://$target_ip:$port$health_path" direct "$expected_hash"
            wait_up "$target" "$active"
            wait_up "$active" "$active"
            commit_route "$active" "$sequence" "$sha" "$active" "$expected_hash"
            exit 0
        fi
        banner 3 '대기 슬롯 HTTP 200 확인'
        probe "$target" "http://$target_ip:$port$health_path" direct "$expected_hash"
        banner 4 'HAProxy 트래픽 전환'
        wait_up "$target"
        next_route=$target
        if [[ "$domain" == frontend ]]; then next_route=${target}_only; fi
        commit_route "$next_route" "$sequence" "$sha" "$target" "$expected_hash"
        banner 5 '이전 슬롯 연결 종료 대기'
        wait_idle "$active"
        ;;
    *) fail '알 수 없는 배포 단계' ;;
esac
