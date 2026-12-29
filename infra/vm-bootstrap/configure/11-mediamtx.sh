#!/usr/bin/env bash
# 역할: MediaMTX 설치 (WHIP 송출 / WHEP 시청, systemd 서비스)
# 선택 환경변수:
#   MEDIAMTX_VERSION (기본: v1.23.0)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" != 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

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
