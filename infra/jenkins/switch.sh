#!/usr/bin/env bash
set -eu

HAPROXY_SOCK='/run/haproxy/admin.sock'
MAP_DIR='/etc/haproxy/deploy-maps'

domain=$1
color=$2
case "$domain" in
    backend|frontend|video|admin) ;;
    *) exit 1 ;;
esac
case "$color" in
    blue|green) ;;
    *) exit 1 ;;
esac

map="$MAP_DIR/$domain.map"
python3 - "$map" "$color" "$HAPROXY_SOCK" <<'PY'
import socket
import sys

path, color, sock_path = sys.argv[1:]
with socket.socket(socket.AF_UNIX) as client:
    client.connect(sock_path)
    client.sendall(f"set map {path} active {color}\n".encode())
    client.shutdown(socket.SHUT_WR)
    response = client.makefile("r").read().strip()
    if response:
        sys.exit(response)
PY

sed -i -E "s/^([[:space:]]*active[[:space:]]+)[^[:space:]]+/\1$color/" "$map"
