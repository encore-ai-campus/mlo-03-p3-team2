import hashlib
from pathlib import Path
import os
import shutil
import subprocess
import sys

import pytest


DEPLOY_SCRIPT = Path(__file__).resolve().parents[2] / "scripts/deploy.sh"

STAT_ROWS = """\
# pxname,svname,status,qcur,scur
backend_blue,BACKEND,UP,0,0
backend_green,BACKEND,UP,0,0
frontend_blue,BACKEND,UP,0,0
frontend_blue,blue,UP,0,0
frontend_blue,green,UP,0,0
frontend_green,BACKEND,UP,0,0
frontend_green,blue,UP,0,0
frontend_green,green,UP,0,0
frontend_blue_only,BACKEND,UP,0,0
frontend_green_only,BACKEND,UP,0,0
"""

RUNTIME = r"""
read -r command
case "$command" in
    'show map '*) printf '0xab active %s\n' "$(cat live)" ;;
    'show stat') cat stats ;;
    'set map '*)
        color=$(awk '{print $NF}' <<< "$command")
        printf '%s\n' "$color" > live
        printf '%s\n' "$color" >> switches
        ;;
    *) exit 2 ;;
esac
"""

HTTP = r"""
while (( $# > 1 )); do
    case "$1" in
        -D) headers=$2; shift ;;
        -o) body=$2; shift ;;
    esac
    shift
done
status=200
case "$1" in
    https://*)
        route=$(cat live)
        color=${route%_only}
        if [[ "$SCENARIO" == rollback && "$color" == green ]]; then status=503; fi
        if [[ "$SCENARIO" == failover && "$route" == blue ]]; then color=green; fi
        ;;
    *)
        color=green
        if [[ "$SCENARIO" == reverse ]]; then color=blue; fi
        if [[ "$SCENARIO" == unhealthy ]]; then status=503; fi
        if [[ "$1" == http://192.168.0.165:* ]]; then
            color=blue
            if [[ "$SCENARIO" == sync_failure ]]; then status=503; fi
        fi
        ;;
esac
printf 'HTTP/1.1 %s\r\nX-Deployment-Color: %s\r\n\r\n' "$status" "$color" > "$headers"
if [[ "$DOMAIN" == backend ]]; then
    printf '{"status":"ok","deployment_color":"%s"}\n' "$color" > "$body"
else
    printf '<h1>test</h1>\n' > "$body"
fi
printf '%s' "$status"
"""


@pytest.mark.parametrize(
    ("domain", "scenario", "exit_code", "final_route", "switches"),
    [
        ("backend", "normal", 0, "green", ["green"]),
        ("backend", "reverse", 0, "blue", ["blue"]),
        ("backend", "changed", 1, "green", []),
        ("frontend", "normal", 0, "green", ["blue_only", "green_only", "green"]),
        ("backend", "unhealthy", 1, "blue", []),
        ("frontend", "rollback", 1, "blue_only", ["blue_only", "green_only", "blue_only"]),
        ("frontend", "sync_failure", 1, "green_only", ["blue_only", "green_only"]),
        ("frontend", "backup_down", 1, "green_only", ["blue_only", "green_only"]),
        ("frontend", "resume", 0, "green", ["green"]),
        ("frontend", "failover", 1, "blue", []),
        ("backend", "lock_timeout", 1, "blue", []),
        ("backend", "stale", 1, "blue", []),
        ("backend", "mismatch", 1, "blue", []),
    ],
)
def test_deploy_routing(
    tmp_path: Path,
    domain: str,
    scenario: str,
    exit_code: int,
    final_route: str,
    switches: list[str],
) -> None:
    bash = shutil.which("bash")
    assert bash, "Run this test with Bash and GNU coreutils on PATH."
    mocks = tmp_path / "bin"
    mocks.mkdir()
    stubs = {
        "curl": HTTP,
        "socat": RUNTIME,
        "flock": r"""[[ "$*" == "-w 1200 9" ]]
[[ "$SCENARIO" != lock_timeout ]]
""",
        "sleep": "exit 0",
    }
    if os.name == "nt":
        stubs["python3"] = 'exec "$DEPLOY_TEST_PYTHON" "$@"'
    for name, body in stubs.items():
        stub = mocks / name
        stub.write_bytes(f"#!/usr/bin/env bash\nset -eu\n{body}\n".encode())
        stub.chmod(0o755)

    # 실제 운영 경로는 격리된 파일로 대체하고 배포 제어 흐름을 그대로 실행한다.
    script = DEPLOY_SCRIPT.read_text(encoding="utf-8")
    script = script.replace("/etc/haproxy/deploy-maps/$domain.map", "$PWD/$domain.map")
    script = script.replace("/var/lib/enshora-deploy/deploy.lock", "$PWD/deploy.lock")
    (tmp_path / "deploy.sh").write_bytes(script.encode())
    start_route = "green_only" if scenario == "resume" else ("green" if scenario == "reverse" else "blue")
    (tmp_path / "live").write_bytes(f"{start_route}\n".encode())
    stats = STAT_ROWS
    if scenario == "backup_down":
        stats = stats.replace("frontend_green,blue,UP", "frontend_green,blue,DOWN")
    (tmp_path / "stats").write_bytes(stats.encode())
    (tmp_path / "switches").touch()
    (tmp_path / "ssh.log").touch()
    initial_route = "green" if scenario == "mismatch" else start_route
    sequence = {"stale": 3, "resume": 2}.get(scenario, 0)
    deployed_sha = ("a" if scenario == "resume" else "0") * 40
    map_file = tmp_path / f"{domain}.map"
    map_file.write_bytes(f"active {initial_route}\n# {sequence} {deployed_sha}\n".encode())
    digest = hashlib.sha256(b"<h1>test</h1>\n").hexdigest()
    # Publish Over SSH calls run in separate sessions. Record node operations locally.
    driver = r"""
set -e
export PATH="$PWD/bin:$PATH"
active=blue target=green
if [[ "$SCENARIO" == resume || "$SCENARIO" == reverse ]]; then active=green target=blue; fi
if [[ "$SCENARIO" == failover ]]; then active=green target=blue; fi
proxy() { bash deploy.sh "$DOMAIN" "$1" "$2" "$HASH"; }
node() { printf '%s %s %s node\n' "$(cat live)" "$1" "$2" >> ssh.log; }
proxy prepare "$active"
node install "$target"
if [[ "$SCENARIO" == changed ]]; then
    echo green > live
    sed -i 's/active blue/active green/' "$DOMAIN.map"
fi
proxy switch "$active"
if [[ "$DOMAIN" == frontend ]]; then
    if [[ "$(cat live)" == "${active}_only" ]]; then
        proxy finish "$active"
        node prune "$target"
        exit 0
    fi
    node install "$active"
    proxy finish "$target"
fi
node prune "$active"
"""
    result = subprocess.run(
        [bash, "-c", driver],
        cwd=tmp_path,
        env=os.environ | {
            "DEPLOY_TEST_PYTHON": Path(sys.executable).as_posix(),
            "DOMAIN": domain,
            "HASH": digest if domain == "frontend" else "",
            "SCENARIO": scenario,
            "RELEASE_SHA": "a" * 40,
            "RELEASE_SEQUENCE": "2",
        },
        capture_output=True,
        encoding="utf-8",
        timeout=45,
        check=False,
    )

    assert result.returncode == exit_code, result.stdout + result.stderr
    assert "HAProxy 공용 잠금 대기" in result.stdout
    if scenario == "lock_timeout":
        assert "HAProxy 공용 잠금 획득" not in result.stdout
        assert "[STEP 1]" not in result.stdout
    else:
        assert result.stdout.index("HAProxy 공용 잠금 획득") < result.stdout.index("[STEP 1]")
    assert (tmp_path / "live").read_text().strip() == final_route
    assert (tmp_path / "switches").read_text().splitlines() == switches
    disk_route = initial_route if scenario == "mismatch" else final_route
    assert map_file.read_text().splitlines()[0] == f"active {disk_route}"
    ssh_log = (tmp_path / "ssh.log").read_text()
    if scenario == "changed":
        assert "운영 슬롯 변경" in result.stderr and " prune " not in ssh_log
    if scenario == "reverse":
        assert " install blue " in ssh_log and " prune green " in ssh_log
    if scenario == "normal":
        assert "[STEP 5]" in result.stdout and " prune " in ssh_log
        if domain == "frontend":
            install_rows = [row for row in ssh_log.splitlines() if " install " in row]
            assert len(install_rows) == 2
            assert install_rows[0].startswith("blue_only ") and " install green " in install_rows[0]
            assert install_rows[1].startswith("green_only ") and " install blue " in install_rows[1]
            assert ssh_log.splitlines()[-1].startswith("green ")
    if scenario == "sync_failure":
        assert result.stdout.count("HTTP 503") == 10 and "[STEP 5]" in result.stdout
        assert " prune " not in ssh_log
        assert map_file.read_text().splitlines()[1] == f"# 2 {'a' * 40}"
    if scenario == "backup_down":
        assert "DOWN" in result.stderr and " prune " not in ssh_log
    if scenario == "resume":
        assert "[STEP 2]" not in result.stdout
        assert " install blue " in ssh_log and " install green " not in ssh_log
    if scenario in ("unhealthy", "rollback"):
        assert result.stdout.count("HTTP 503") == 10 and "[STEP 5]" not in result.stdout
    if scenario == "unhealthy":
        assert "[STEP 4]" not in result.stdout
    if scenario in ("stale", "mismatch", "failover", "lock_timeout"):
        assert not ssh_log
