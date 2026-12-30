#!/usr/bin/env bash
# 역할: MediaMTX 설치 및 설정 (WHIP 송출 / WHEP 시청, systemd 서비스)
# 선택 환경변수:
#   MEDIAMTX_VERSION (기본: v1.23.0)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" != 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

MEDIAMTX_VERSION="${MEDIAMTX_VERSION:-v1.23.0}"
if ! command -v wget >/dev/null; then
    apt-get update
    apt-get install -y wget
fi

echo "[1/3] MediaMTX ${MEDIAMTX_VERSION} 다운로드..."
mkdir -p /opt/mediamtx /etc/mediamtx
wget -qO /tmp/mediamtx.tar.gz \
    "https://github.com/bluenviron/mediamtx/releases/download/${MEDIAMTX_VERSION}/mediamtx_${MEDIAMTX_VERSION}_linux_amd64.tar.gz"
tar -xzf /tmp/mediamtx.tar.gz -C /opt/mediamtx mediamtx
rm -f /tmp/mediamtx.tar.gz

id mediamtx >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin mediamtx
install -d -m 755 -o mediamtx -g mediamtx /var/lib/mediamtx /var/lib/mediamtx/recordings

SRC_DIR=/tmp/vm-bootstrap

echo "[2/3] 설정 파일 준비..."
install -m 644 "${SRC_DIR}/mediamtx.yml" /etc/mediamtx/mediamtx.yml
install -m 644 "${SRC_DIR}/mediamtx.service" /etc/systemd/system/mediamtx.service

echo "[3/3] 서비스 시작..."
systemctl daemon-reload
systemctl enable mediamtx
systemctl restart mediamtx
sleep 2
systemctl is-active mediamtx
/opt/mediamtx/mediamtx --version
ss -lntup | grep mediamtx

INSTALL_LIVE_API="${INSTALL_LIVE_API:-true}"
if [ "${INSTALL_LIVE_API}" = true ]; then
    apt-get update
    apt-get install -y software-properties-common ffmpeg
    add-apt-repository -y ppa:deadsnakes/ppa
    apt-get update
    apt-get install -y python3.14 python3.14-venv

    id -u enshora-live >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin enshora-live
    install -d -m 755 -o enshora-live -g enshora-live /srv/fastapi-live /srv/fastapi-live/releases

    if [ -n "${MINIO_ACCESS_KEY:-}" ] && [ -n "${MINIO_SECRET_KEY:-}" ]; then
        install -o root -g root -m 600 /dev/null /etc/enshora-live-recorder.env
        python3 - <<'PY' > /etc/enshora-live-recorder.env
import os

for key in ("MINIO_ACCESS_KEY", "MINIO_SECRET_KEY"):
    value = os.environ[key].replace("\\", "\\\\").replace('"', '\\"')
    print(f'{key}="{value}"')
PY
    else
        echo "[안내] enshora-live-recorder.service 시작 전에 /etc/enshora-live-recorder.env에 MINIO_ACCESS_KEY와 MINIO_SECRET_KEY를 설정하세요 (root:root, 600)."
    fi

    write_live_unit() {
        local name="$1" user="$2" args="$3" options="" restart=always
        if [ "$name" = enshora-live ]; then
            restart=on-failure
        fi
        if [ "$name" = enshora-live-recorder ]; then
            options="EnvironmentFile=/etc/enshora-live-recorder.env
Nice=19"
        fi
        cat > "/etc/systemd/system/${name}.service" <<EOF
[Unit]
Description=Enshora ${name}
After=network-online.target
Wants=network-online.target
ConditionFileIsExecutable=/srv/fastapi-live/current/.venv/bin/python

[Service]
User=${user}
${options}
WorkingDirectory=/srv/fastapi-live/current
ExecStart=/srv/fastapi-live/current/.venv/bin/python -m ${args}
Restart=${restart}
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    }

    write_live_unit enshora-live enshora-live "uvicorn live.main:app --host 0.0.0.0 --port 8000 --workers 1"
    write_live_unit enshora-live-product-sync enshora-live live.sync.product_catalog
    write_live_unit enshora-live-recorder mediamtx live.recording.uploader

    systemctl daemon-reload
    systemctl enable enshora-live.service enshora-live-product-sync.service enshora-live-recorder.service
fi
