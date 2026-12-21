#!/usr/bin/env bash
# 이미 systemd로 운영 중인 FastAPI 노드만 갱신한다.
set -euo pipefail
color=$1 sha=$2
root=/srv/fastapi
unit=enshora-backend.service
case "$color:$(hostname -s)" in
    blue:fastapi-01|green:fastapi-02) ;;
    *) echo 'FastAPI 호스트와 색상이 다릅니다.' >&2; exit 1 ;;
esac
[[ "$sha" =~ ^[0-9a-f]{40}$ && -L "$root/current" ]]
previous=$(readlink -e "$root/current")
[[ "$previous" == "$root/releases/"* ]]
exec 8>"$root/.deploy.lock"
flock -n 8

healthy() {
    curl -fsS --max-time 4 http://127.0.0.1:8000/health |
        python3 -c 'import json, sys
data = json.load(sys.stdin)
sys.exit(data.get("status") != "ok" or data.get("deployment_color") != sys.argv[1])' "$color"
}

activate() {
    ln -s -- "$1" "$root/.current.$$"
    mv -Tf -- "$root/.current.$$" "$root/current"
    systemctl restart "$unit"
    for attempt in {1..20}; do
        if healthy; then return 0; fi
        sleep 2
    done
    return 1
}

release=$(mktemp -d "$root/releases/$sha.XXXXXXXX")
chmod 755 "$release"
tar -xf release.tar -C "$release" --no-same-owner --no-same-permissions
# 기존 배포에서 쓰던 노드별 설정을 유지한다.
source_env="$previous/.env"
if [[ ! -f "$source_env" ]]; then source_env="$root/.env"; fi
umask 077
sed -E '/^[[:space:]]*(export[[:space:]]+)?DEPLOYMENT_COLOR[[:space:]]*=/d' "$source_env" > "$release/.env"
printf '\nDEPLOYMENT_COLOR=%s\n' "$color" >> "$release/.env"
umask 022

# SSH가 root여도 의존성 설치는 일반 계정으로 실행한다.
user=$(systemctl show -p User --value "$unit")
if [[ -z "$user" || "$user" == root || "$user" == 0 ]]; then
    user=nobody
else
    chown "$user" "$release/.env"
fi
[[ $(id -u "$user") != 0 ]]
install -d -o "$user" -m 0755 "$release/.venv"
cd "$release"
runuser -u "$user" -- /usr/bin/python3.14 -m venv .venv
runuser -u "$user" -- .venv/bin/python -m pip install --no-cache-dir --no-input -r requirements.txt
chown -hR root:root .venv

trap 'echo "이전 릴리스 복구" >&2; activate "$previous"' EXIT
activate "$release"
trap - EXIT
echo "$color 배포 완료 $sha"
