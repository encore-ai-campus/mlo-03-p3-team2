#!/usr/bin/env bash
set -euo pipefail

action=$1
active=$2
target=$3
url=https://enshora.kro.kr
expected_hash=$4
release_id=$5
socket=/run/haproxy/admin.sock
map=/etc/haproxy/maps/frontend.map

case "$active:$target" in
    blue:green|green:blue) ;;
    *) echo '운영·대기 색상을 확인할 수 없습니다.' >&2; exit 1 ;;
esac

primary=frontend_$active
protected="$primary"_only
next_protected="frontend_$target"_only
work=$(mktemp -d)
map_tmp=
rollback_mode=

runtime() {
    printf '%s\n' "$1" | nc -w 5 -U "$socket"
}

runtime_mode() {
    local entries
    entries=$(runtime "show map $map") || return 1
    printf '%s\n' "$entries" | awk '
        $2 == "active" { mode = $3; count++ }
        END { if (count != 1) exit 1; print mode }
    '
}

require_mode() {
    [[ "$(runtime_mode)" == "$1" && "$(cat "$map")" == "active $1" ]]
}

set_mode() {
    local response
    response=$(runtime "set map $map active $1") || return 1
    [[ -z "$response" && "$(runtime_mode)" == "$1" ]]
}

persist_mode() {
    map_tmp=$(mktemp "$map.XXXXXX") || return 1
    cp -p -- "$map" "$map_tmp" || return 1
    printf 'active %s\n' "$1" > "$map_tmp" || return 1
    mv -Tf -- "$map_tmp" "$map" || return 1
    map_tmp=
}

cleanup() {
    local result=$?
    trap - EXIT
    if [[ -n "$rollback_mode" ]]; then
        if set_mode "$rollback_mode" && persist_mode "$rollback_mode"; then
            echo "HAProxy 라우팅을 $rollback_mode 상태로 복귀시켰습니다." >&2
        else
            echo 'HAProxy 라우팅 복구에 실패했습니다. 런타임과 맵 파일을 확인하세요.' >&2
            result=1
        fi
    fi
    if [[ -n "$map_tmp" ]]; then rm -f -- "$map_tmp"; fi
    rm -rf -- "$work"
    exit "$result"
}

trap cleanup EXIT
trap 'exit 1' HUP INT TERM

backend_state() {
    local stats
    stats=$(runtime 'show stat') || return 1
    printf '%s\n' "$stats" | awk -F, -v backend="frontend_$1" '
        NR == 1 {
            sub(/^# /, "", $1)
            for (i = 1; i <= NF; i++) field[$i] = i
        }
        $1 == backend && $2 == "BACKEND" && field["status"] && field["qcur"] && field["scur"] {
            print $(field["status"]), $(field["qcur"]), $(field["scur"])
            count++
        }
        END { if (count != 1) exit 1 }
    '
}

require_up() {
    local state
    state=$(backend_state "$1") || return 1
    if [[ "$state" != 'UP '* ]]; then
        echo "frontend_$1 상태가 UP이 아닙니다: $state" >&2
        return 1
    fi
}

verify_https() {
    local status
    status=$(curl -fsS --max-time 8 -H 'Cache-Control: no-cache' \
        -D "$work/headers" -o "$work/response" -w '%{http_code}' \
        "$url/?deploy=$release_id") || return 1

    [[ "$status" == 200 ]] || return 1
    awk -v expected="$1" '
        tolower($1) == "x-deployment-color:" {
            sub(/\r$/, "", $2)
            color = $2
            count++
        }
        END { exit !(count == 1 && color == expected) }
    ' "$work/headers" || return 1
    printf '%s  %s\n' "$expected_hash" "$work/response" | sha256sum --check --status
}

if [[ "$action" == prepare ]]; then
    current=$(runtime_mode)
    if [[ "$current" != "$primary" && "$current" != "$protected" ]] ||
        ! require_mode "$current"; then
        echo '실제 응답 색상과 HAProxy 운영 맵이 다릅니다. 배포를 중단합니다.' >&2
        exit 1
    fi
    require_up "$active"

    # 기존 배포가 중단된 경우 같은 운영 색상의 단독 상태에서 다시 시작할 수 있다.
    rollback_mode=$current
    if [[ "$current" != "$protected" ]]; then
        set_mode "$protected"
        persist_mode "$protected"
    fi
    for ((attempt = 0; attempt < 60; attempt++)); do
        require_mode "$protected"
        require_up "$active"
        state=$(backend_state "$target")
        if [[ "$state" == *' 0 0' ]]; then
            rollback_mode=
            echo "frontend_$target 대기열과 연결이 비어 있습니다. 이 서버를 장애조치에서 제외했습니다."
            exit 0
        fi
        sleep 2
    done
    echo "frontend_$target 연결 또는 대기열이 남아 있어 배포를 중단했습니다." >&2
    exit 1
fi

require_mode "$protected" || {
    echo 'HAProxy가 예상한 단독 라우팅 상태가 아닙니다.' >&2
    exit 1
}
require_up "$active"
require_up "$target"
rollback_mode=$protected

if [[ "$action" == switch ]]; then
    set_mode "$next_protected"
    for ((attempt = 0; attempt < 5; attempt++)); do
        if verify_https "$target"; then
            persist_mode "$next_protected"
            rollback_mode=
            echo "HTTPS에서 frontend_$target 색상과 새 index.html 응답을 확인했습니다."
            exit 0
        fi
        sleep 2
    done
    echo 'HTTPS에서 전환한 색상과 배포한 HTML을 확인하지 못했습니다.' >&2
    exit 1
fi

[[ "$action" == finish ]]
verify_https "$active"
set_mode "$primary"
persist_mode "$primary"
rollback_mode=
echo "frontend_$active 운영, frontend_$target 자동 장애조치 대기 상태를 확인했습니다."
