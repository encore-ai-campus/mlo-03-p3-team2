#!/usr/bin/env bash
# 역할: MediaMTX 설치 (WHIP 송출 / WHEP 시청, systemd 서비스)
# 선택 환경변수:
#   MEDIAMTX_VERSION (기본: v1.23.0)

set -euo pipefail

MEDIAMTX_VERSION="${MEDIAMTX_VERSION:-v1.23.0}"
SRC_DIR=/tmp/vm-bootstrap

echo "[1/3] MediaMTX ${MEDIAMTX_VERSION} 다운로드..."
mkdir -p /opt/mediamtx /etc/mediamtx
wget -qO /tmp/mediamtx.tar.gz \
    "https://github.com/bluenviron/mediamtx/releases/download/${MEDIAMTX_VERSION}/mediamtx_${MEDIAMTX_VERSION}_linux_amd64.tar.gz"
tar -xzf /tmp/mediamtx.tar.gz -C /opt/mediamtx mediamtx
rm -f /tmp/mediamtx.tar.gz

echo "[2/3] 실행 계정과 설정 파일 준비..."
id mediamtx >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin mediamtx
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
