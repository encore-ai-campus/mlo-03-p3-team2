"""실제 HAProxy 소켓과 운영 서버 대신 임시 파일과 모의 명령을 사용한다."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2] / "infra/jenkins"
BASH = shutil.which("bash")
DIGEST = hashlib.sha256(b"index").hexdigest()

RUNTIME = r"""
read -r command
case "$command" in
    'show servers state')
        echo '1 fastapi-server 1 blue 192.168.0.167'
        echo '1 fastapi-server 2 green 192.168.0.168' ;;
    'show stat')
        echo '# pxname,svname,status,qcur,scur'
        for slot in blue green; do
            echo "fastapi-server,$slot,$(cat "$slot"),0,0"
            echo "frontend_$slot,BACKEND,UP,0,0"
        done ;;
    'set server '*)
        read -r _ _ pair _ state <<< "$command"
        case "$state" in ready) value=UP;; drain) value=DRAIN;; maint) value=MAINT;; esac
        echo "$value" > "${pair#*/}" ;;
    'show map '*) echo "0x01 active $(cat live)" ;;
    'set map '*) echo "${command##* }" > live ;;
    *) exit 1 ;;
esac
"""

HTTP = r"""
if [[ "$DOMAIN" == frontend ]]; then
    while (( $# > 1 )); do
        case "$1" in -D) headers=$2 ;; -o) body=$2 ;; esac
        shift
    done
    mode=$(cat live)
    color=${mode#frontend_}
    printf 'x-deployment-color: %s\r\n' "${color%_only}" > "$headers"
    printf index > "$body"
    if [[ "$FAIL" == rollback ]]; then printf 503; else printf 200; fi
else
    color=blue
    if [[ "${!#}" == http://* ]]; then
        if [[ "$FAIL" != unhealthy ]]; then color=green; fi
    elif [[ $(cat blue) != UP && "$FAIL" != rollback ]]; then
        color=green
    fi
    printf '{"status":"ok","deployment_color":"%s"}' "$color"
fi
"""


@pytest.mark.parametrize("script", sorted(ROOT.glob("*/*.sh")))
def test_shell_syntax(script):
    subprocess.run([BASH, "-n", script.name], cwd=script.parent, check=True)


@pytest.mark.parametrize("domain", ["backend", "frontend"])
@pytest.mark.parametrize("scenario", ["normal", "rollback", "mismatch"])
def test_proxy(tmp_path, domain, scenario):
    run_proxy(tmp_path, domain, scenario)


def test_wrong_backend_health(tmp_path):
    run_proxy(tmp_path, "backend", "unhealthy")


def run_proxy(path, domain, scenario):
    for name, body in {"runtime-test": RUNTIME, "curl": HTTP, "sleep": "exit 0",
                       "python3": 'exec "$PYTHON" "$@"'}.items():
        stub = path / name
        stub.write_bytes(f"#!/usr/bin/env bash\nset -eu\n{body}\n".encode())
        stub.chmod(0o755)
    common = (ROOT / "runtime.sh").read_text(encoding="utf8")
    common = common[:common.index("runtime() {")] + 'runtime() { echo "$1" | runtime-test; }\n'
    script = common + (ROOT / domain / "proxy.sh").read_text(encoding="utf8")
    script = script.replace("/etc/haproxy/maps/frontend.map", "$PWD/frontend.map")
    (path / "proxy.sh").write_bytes(script.encode())
    (path / "blue").write_bytes(b"UP\n")
    (path / "green").write_bytes(b"MAINT\n")
    (path / "frontend.map").write_bytes(b"active frontend_blue\n")
    (path / "live").write_bytes(b"frontend_blue\n")

    def phase(action, active, target):
        result = subprocess.run(
            [BASH, "-c", 'PATH="$PWD:$PATH" bash proxy.sh "$@"', "_",
             action, active, target, DIGEST, "test"],
            cwd=path, timeout=60, capture_output=True, encoding="utf8",
            env=os.environ | {"FAIL": scenario, "DOMAIN": domain, "PYTHON": Path(sys.executable).as_posix()},
        )
        return result.returncode == 0

    if scenario == "mismatch":
        assert not phase("prepare", "green", "blue")
        return
    assert phase("prepare", "blue", "green")
    success = scenario == "normal"
    assert phase("switch", "blue", "green") == success
    if success:
        assert phase("prepare", "green", "blue")
        if domain == "frontend":
            assert phase("finish", "green", "blue")
    if domain == "frontend":
        expected = "frontend_green" if success else "frontend_blue_only"
        assert (path / "live").read_text().strip() == expected
        assert (path / "frontend.map").read_text().strip() == f"active {expected}"
    else:
        assert (path / "blue").read_text().strip() == ("MAINT" if success else "UP")
        assert (path / "green").read_text().strip() == ("UP" if success else "MAINT")


@pytest.mark.parametrize("domain", ["frontend", "backend"])
def test_packaged_proxy_stops_on_socket_error(tmp_path, domain):
    common = (ROOT / "runtime.sh").read_text(encoding="utf8")
    common = common.replace("/run/haproxy/admin.sock", "./missing.sock")
    script = common + (ROOT / domain / "proxy.sh").read_text(encoding="utf8")
    (tmp_path / "proxy.sh").write_bytes(script.encode())
    python = tmp_path / "python3"
    python.write_bytes(b'#!/bin/bash\nexec "$PYTHON" "$@"\n')
    python.chmod(0o755)
    result = subprocess.run(
        [BASH, "-c", 'PATH="$PWD:$PATH" bash proxy.sh prepare blue green abc test'],
        cwd=tmp_path, capture_output=True, timeout=10,
        env=os.environ | {"PYTHON": Path(sys.executable).as_posix(), "PYTHONUTF8": "1"},
    )
    assert result.returncode != 0
    assert b"HAProxy ./missing.sock [show" in result.stderr
