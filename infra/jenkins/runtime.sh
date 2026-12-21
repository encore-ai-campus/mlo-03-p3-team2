# 두 proxy.sh 앞에 붙여 Publish Over SSH로 함께 전송한다.
set -Eeuo pipefail
readonly deploy_phase=$1
trap 'echo "HAProxy $deploy_phase 실패 (proxy.sh:$LINENO, 종료 코드 $?)" >&2' ERR
socket=/run/haproxy/admin.sock
echo "HAProxy $1: $2 -> $3, socket=$socket"

runtime() {
    python3 - "$socket" "$1" <<'PY'
import socket
import sys

path, command = sys.argv[1:]
try:
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(5)
        connection.connect(path)
        connection.sendall((command + "\n").encode())
        connection.shutdown(socket.SHUT_WR)
        with connection.makefile() as stream:
            print(stream.read(), end="")
except (OSError, AttributeError) as exc:
    sys.exit(f"HAProxy {path} [{command}] 실패: {exc}")
PY
}
