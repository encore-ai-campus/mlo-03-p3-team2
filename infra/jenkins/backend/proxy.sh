#!/usr/bin/env bash
set -euo pipefail
action=$1 active_color=$2 target_color=$3
host=enshora.kro.kr proxy=192.168.0.164 public_path=/api/health
backend=fastapi-server

# 기존 HAProxy 설정의 서버 이름을 IP로 확인한다.
pair=$(runtime 'show servers state' | awk -v backend="$backend" '
    $2 == backend && ($5 == "192.168.0.165" || $5 == "192.168.0.167") { blue=$4; b++; bi=$5 }
    $2 == backend && ($5 == "192.168.0.166" || $5 == "192.168.0.168") { green=$4; g++; gi=$5 }
    END {
        if (b != 1 || g != 1) {
            print "HAProxy " backend " 서버 매칭 실패: blue=" b+0 ", green=" g+0 > "/dev/stderr"
            exit 1
        }
        print blue, green, bi, gi
    }')
read -r blue green blue_ip green_ip <<< "$pair"
case "$active_color:$target_color" in
    blue:green) active=$blue target=$green ip=$green_ip ;;
    green:blue) active=$green target=$blue ip=$blue_ip ;;
    *) exit 1 ;;
esac

server() {
    runtime 'show stat' | awk -F, -v backend="$backend" -v name="$1" '
        NR == 1 {
            sub(/^# /, "", $1)
            for (i = 1; i <= NF; i++) field[$i] = i
        }
        $1 == backend && $2 == name && field["status"] && field["qcur"] && field["scur"] {
            print $(field["status"]) "|" $(field["qcur"]) "|" $(field["scur"])
            count++
        }
        END { if (count != 1) exit 1 }'
}
status_of() { server "$1" | cut -d '|' -f 1; }
set_state() {
    local response
    response=$(runtime "set server $backend/$1 state $2") || return 1
    [[ -z "$response" ]] || { echo "$response" >&2; return 1; }
}
wait_up() {
    local attempt
    for attempt in {1..20}; do
        [[ $(status_of "$1") == UP ]] && return 0
        sleep 2
    done
    return 1
}
idle() {
    local status queued sessions
    IFS='|' read -r status queued sessions <<< "$(server "$1")"
    [[ "$queued" == 0 && "$sessions" == 0 ]]
}
health_color() {
    curl --fail --silent --show-error --max-time 5 "$@" |
        python3 -c 'import json, sys; p = json.load(sys.stdin); assert p.get("status") == "ok"; print(p.get("deployment_color") or "")'
}
public_color() {
    health_color --resolve "$host:443:$proxy" "https://$host$public_path"
}
wait_public() {
    local attempt matches=0
    for attempt in {1..12}; do
        if [[ $(public_color) == "$1" ]]; then
            (( matches += 1 ))
            (( matches >= 3 )) && return 0
        else
            matches=0
        fi
        sleep 2
    done
    return 1
}

current=$(public_color)
if [[ $(status_of "$active") != UP || "$current" != "$active_color" ]]; then
    echo "배포 중단: HAProxy가 예상한 운영 서버($active_color)를 확인하지 못했습니다." >&2
    exit 1
fi
target_state=$(status_of "$target")
if [[ "$target_state" != MAINT* && "$target_state" != DRAIN* ]] || ! idle "$target"; then
    echo "배포 중단: 대기 서버 $target_color 상태=$target_state. 연결이 없는 MAINT 또는 DRAIN이어야 합니다." >&2
    exit 1
fi
if [[ "$target_state" == DRAIN* ]]; then set_state "$target" maint; fi
[[ $(status_of "$target") == MAINT* ]]
idle "$target"

if [[ "$action" == prepare ]]; then exit 0; fi
[[ "$action" == switch ]]

case "$ip" in
    192.168.0.165|192.168.0.166) verified=$(health_color -H "Host: $host" "http://$ip/api/health") ;;
    *) verified=$(health_color "http://$ip:8000/health") ;;
esac
if [[ "$verified" != "$target_color" ]]; then
    echo "전환 중단: 대상 경로 응답 색상=$verified, 예상=$target_color" >&2
    exit 1
fi

rollback_switch() {
    result=$?
    trap - EXIT
    if (( result != 0 )); then
        echo "전환 실패: $active_color 트래픽을 복구합니다." >&2
        if set_state "$active" ready && wait_up "$active"; then
            if set_state "$target" drain && idle "$target"; then
                set_state "$target" maint || true
            fi
        fi
    fi
    exit "$result"
}
trap rollback_switch EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
set_state "$target" ready
wait_up "$target"
set_state "$active" drain
[[ $(status_of "$active") == DRAIN* ]]
wait_public "$target_color"
for attempt in {1..60}; do
    idle "$active" && break
    sleep 2
done
idle "$active"
set_state "$active" maint
[[ $(status_of "$active") == MAINT* ]]
idle "$active"
wait_public "$target_color"
trap - EXIT
