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
    'show map '*)
        if [[ "$SCENARIO" == missing_map ]]; then echo 'Unknown map'; exit 0; fi
        printf '0xab active %s\n' "$(cat live)" ;;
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
        if [[ "$1" == http://192.168.0.167:* ]]; then color=blue; fi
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


@pytest.mark.parametrize("script", sorted(ROOT.rglob("*.sh")))
def test_shell_syntax(script):
    subprocess.run([BASH, "-n", script.name], cwd=script.parent, check=True)


def package(path, domain, mock=True):
    common = (ROOT / "runtime.sh").read_text(encoding="utf8")
    if mock:
        common = common[:common.index("runtime() {")] + 'runtime() { echo "$1" | runtime-test; }\n'
    script = common + (ROOT / "proxy.sh").read_text(encoding="utf8")
    script = script.replace("/run/haproxy/", "./").replace("/etc/haproxy/deploy-maps/", "./")
    (path / "proxy.sh").write_bytes(script.encode())
    stubs = {"runtime-test": RUNTIME, "curl": HTTP, "sleep": "exit 0", "flock": "exit 0",
             "python3": 'exec "$PYTHON" "$@"'}
    for name, body in stubs.items():
        stub = path / name
        stub.write_bytes(f"#!/usr/bin/env bash\nset -eu\n{body}\n".encode())
        stub.chmod(0o755)


@pytest.mark.parametrize("domain", ["backend", "frontend"])
@pytest.mark.parametrize("scenario", ["normal", "reverse", "rollback", "mismatch", "missing_map",
                                      "unhealthy", "socket_error"])
def test_proxy(tmp_path, domain, scenario):
    package(tmp_path, domain, mock=scenario != "socket_error")
    active, target = ("green", "blue") if scenario == "reverse" else ("blue", "green")
    (tmp_path / "stats").write_bytes(STAT_ROWS.encode())
    (tmp_path / "live").write_bytes((active + "\n").encode())
    disk = target if scenario == "mismatch" else active
    mapping = tmp_path / f"{domain}.map"
    mapping.write_bytes(f"active {disk}\n# keep\n".encode())
    digest = hashlib.sha256(b"<h1>test</h1>\n").hexdigest()

    def phase(action, source, dest):
        result = subprocess.run(
            [BASH, "-c", 'PATH="$PWD:$PATH" bash proxy.sh "$@"', "_",
             action, source, dest, digest, "test", domain],
            cwd=tmp_path, timeout=60, capture_output=True, encoding="utf8",
            env=os.environ | {"SCENARIO": scenario, "DOMAIN": domain,
                              "PYTHON": Path(sys.executable).as_posix(), "PYTHONUTF8": "1"},
        )
        assert "unbound variable" not in result.stderr
        if scenario == "missing_map":
            assert f"{domain}.map" in result.stderr
        if scenario == "socket_error":
            assert "HAProxy ./admin.sock [show" in result.stderr
        return result.returncode == 0

    if scenario in ("missing_map", "mismatch", "socket_error"):
        assert not phase("prepare", active, target)
        assert not (tmp_path / "switches").exists()
        return
    assert phase("prepare", active, target)
    success = scenario in ("normal", "reverse")
    assert phase("switch", active, target) == success
    if success:
        assert phase("prepare", target, active)
        if domain == "frontend":
            assert phase("finish", target, active)
    expected = target if success else active + ("_only" if domain == "frontend" else "")
    assert (tmp_path / "live").read_text().strip() == expected
    assert mapping.read_text().splitlines() == [f"active {expected}", "# keep"]


def _extract_env_validator() -> str:
    groovy = (ROOT / "vars/productionDeploy.groovy").read_text(encoding="utf8")
    marker = "python3 - \"$BACKEND_ENV_FILE\" <<'PY'\n"
    start = groovy.index(marker) + len(marker)
    end = groovy.index("\nPY\n", start)
    return groovy[start:end]


@pytest.mark.parametrize(
    ("content", "expected_missing"),
    [
        (
            "DEPLOYMENT_COLOR=blue\r\n"
            "DB_HOST=db.internal\r\n"
            "DB_PORT=3306\r\n"
            "DB_NAME=enshora\r\n"
            "DB_USER=app\r\n"
            "DB_PASSWORD='fake-password'\r\n"
            'AUTH_SECRET_KEY="fake-auth-key"\r\n'
            "export ADMIN_SIGNUP_KEY=fake-admin-key\r\n",
            [],
        ),
        (
            "DEPLOYMENT_COLOR=\nDB_HOST=db.internal\nDB_PORT=3306\n"
            "DB_NAME=enshora\nDB_USER=app\nDB_PASSWORD=\nAUTH_SECRET_KEY=fake\n",
            ["DB_PASSWORD", "ADMIN_SIGNUP_KEY"],
        ),
    ],
)
def test_backend_env_validation(tmp_path, content, expected_missing):
    env_file = tmp_path / ".env"
    env_file.write_bytes(content.encode("utf8"))
    validator = _extract_env_validator()
    result = subprocess.run(
        [sys.executable, "-c", validator, str(env_file)],
        capture_output=True,
        encoding="utf8",
    )
    if not expected_missing:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0
        for key in expected_missing:
            assert key in result.stderr
        assert "fake" not in result.stderr


def test_backend_node_script_requires_env_and_rewrites_color(tmp_path):
    node_script = (ROOT / "backend/node.sh").read_text(encoding="utf8")
    assert "[[ -s .env ]]" in node_script
    assert "DEPLOYMENT_COLOR=%s" in node_script
    assert "source_env=" not in node_script

    groovy = (ROOT / "vars/productionDeploy.groovy").read_text(encoding="utf8")
    assert "credentialsId: 'enshora-backend-env'" in groovy
    assert "rm -f -- .deploy-work/.env" in groovy
    assert "rm -f -- ${script} release.tar .env;" in groovy
