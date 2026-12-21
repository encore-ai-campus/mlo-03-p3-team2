#!/usr/bin/env bash
set -euo pipefail

host=enshora.kro.kr
case "$1:$(hostname -s)" in
    blue:nginx-01|green:nginx-02) ;;
    *) exit 1 ;;
esac
expected_hash=$2
release_id=$3
root=/var/www/html
index="$root/index.html"

# 같은 파일시스템 안에서 파일을 교체한다.
work=$(mktemp -d "$root/.mlo-index.XXXXXXXX")
has_previous=0
rollback_needed=0

cleanup() {
    local result=$?
    trap - EXIT

    if (( rollback_needed )); then
        if (( has_previous )); then
            if ! mv -Tf -- "$work/previous" "$index"; then
                echo "index.html 복구에 실패했습니다. 백업: $work/previous" >&2
                exit 1
            fi
        elif ! rm -f -- "$index"; then
            echo '새 index.html을 제거하지 못했습니다.' >&2
            exit 1
        fi
        echo 'Nginx 확인에 실패해 이전 상태로 복구했습니다.' >&2
    fi

    rm -f -- "$work/new" "$work/previous" "$work/response"
    rm -rf -- "$work"
    exit "$result"
}

trap cleanup EXIT
trap 'exit 1' HUP INT TERM

mkdir -- "$work/dist"
tar --extract --file=release.tar --directory="$work/dist" --no-same-owner --no-same-permissions
printf '%s  %s\n' "$expected_hash" "$work/dist/index.html" | sha256sum --check --status
install -m 0644 -- "$work/dist/index.html" "$work/new"

# 이전 HTML이 참조할 수 있는 정적 파일을 보존하고 새 HTML은 마지막에 교체한다.
rsync -r --delay-updates --exclude='/index.html' --chmod=D755,F644 -- "$work/dist/" "$root/"

if [[ -e "$index" || -L "$index" ]]; then
    [[ -f "$index" || -L "$index" ]]
    cp -a -- "$index" "$work/previous"
    has_previous=1
fi

rollback_needed=1
mv -Tf -- "$work/new" "$index"

status=$(curl -fsS --noproxy '*' --max-time 10 -H "Host: $host" \
    -H 'Cache-Control: no-cache' -o "$work/response" -w '%{http_code}' \
    "http://127.0.0.1/?deploy=$release_id")

[[ "$status" == 200 ]]
printf '%s  %s\n' "$expected_hash" "$work/response" | sha256sum --check --status

rollback_needed=0
echo 'Nginx에서 새 index.html 응답을 확인했습니다.'
