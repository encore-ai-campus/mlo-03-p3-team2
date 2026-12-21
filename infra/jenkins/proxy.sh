# runtime.sh 뒤에 결합한다. 인자는 단계, 운영 색상, 대상 색상, 해시, 빌드 ID, 영역 순이다.
phase=$1 active=$2 target=$3 digest=$4 domain=$6
fail() { echo "HAProxy $domain $phase: $*" >&2; exit 1; }
case "$active:$target" in blue:green|green:blue) ;; *) fail '색상 오류' ;; esac
[[ "$domain" == backend || "$domain" == frontend ]] || fail '영역 오류'
map=/etc/haproxy/deploy-maps/$domain.map
public_host=enshora.kro.kr
proxy_ip=192.168.0.164
if [[ "$domain" == backend ]]; then
    blue_ip=192.168.0.167; green_ip=192.168.0.168; health_path=/api/health; port=8000
else
    blue_ip=192.168.0.165; green_ip=192.168.0.166; health_path=/; port=80
fi


public_url="https://$public_host$health_path"
target_ip=$blue_ip
if [[ "$target" == green ]]; then target_ip=$green_ip; fi
expected_hash=
primary=$active
next=$target
if [[ "$domain" == frontend ]]; then
    [[ "$digest" =~ ^[0-9a-f]{64}$ ]] || fail 'HTML 해시 오류'
    expected_hash=$digest
    primary=${active}_only
    next=${target}_only
fi

exec 9>"/run/haproxy/jenkins-$domain.lock"
flock -w 30 9 || fail '다른 전환 작업 진행 중'
work=$(mktemp -d)
rollback=0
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
    for ((attempt=1; attempt<=15; attempt++)); do
        state=$(slot_stats "$color") || return 1
        [[ "$state" == *' 0 0' ]] && return 0
        sleep 2
    done
    printf 'HAProxy %s %s: 경고: %s 슬롯에 남은 연결을 정리하기 위해 대기 없이 진행합니다 (%s)\n' \
        "$domain" "$phase" "$color" "$state" >&2
    return 0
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

# 맵의 active 항목 외에는 주석과 기존 설정을 그대로 보존한다.
commit_route() {
    local mode=$1 color=$2 hash=${3:-}
    [[ $(runtime_route) == "$route" && $(cat "$map") == "$disk" ]] || fail '전환 중 맵 변경'
    map_tmp=$(mktemp "$map.XXXXXX")
    cp -p -- "$map" "$map_tmp"
    awk -v mode="$mode" '$1 == "active" { $2=mode } { print }' "$map" > "$map_tmp"
    rollback=1
    set_route "$mode" || fail "맵 전환 실패: $mode"
    probe "$color" "$public_url" public "$hash"
    mv -Tf -- "$map_tmp" "$map"
    rollback=0
}

route=$(runtime_route) || fail "$map active 항목 조회 실패"
disk=$(cat "$map")
disk_route=$(awk '$1 == "active" {print $2}' "$map")
[[ "$route" == "$disk_route" ]] || fail "런타임=$route 디스크=$disk_route"
[[ "${route%_only}" == "$active" ]] || fail "운영 슬롯 불일치: $route"
wait_up "$active"

case "$phase" in
    prepare)
        probe "$active" "$public_url" public
        # 프론트는 설치 중인 노드로 장애조치되지 않게 한다.
        if [[ "$route" != "$primary" ]]; then commit_route "$primary" "$active"; fi
        wait_idle "$target"
        ;;
    switch)
        [[ "$route" == "$primary" ]] || fail '대기 노드 격리 확인 실패'
        probe "$target" "http://$target_ip:$port$health_path" direct "$expected_hash"
        wait_up "$target"
        commit_route "$next" "$target" "$expected_hash"
        ;;
    finish)
        [[ "$domain" == frontend && "$route" == "$primary" ]] || fail '동기화 대상 오류'
        probe "$target" "http://$target_ip:$port$health_path" direct "$expected_hash"
        wait_up "$target" "$active"
        wait_up "$active" "$active"
        commit_route "$active" "$active" "$expected_hash"
        ;;
    *) fail '알 수 없는 단계' ;;
esac
