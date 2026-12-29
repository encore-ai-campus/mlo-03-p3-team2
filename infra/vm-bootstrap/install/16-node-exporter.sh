#!/usr/bin/env bash
# 역할: Prometheus Node Exporter 설치
# 사용법:
#   sudo bash 16-node-exporter.sh

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

# 1. 필수 패키지 확인 및 설치
echo "[1/4] 필수 패키지 확인 및 설치..."
NEED_PKGS=()
for PKG in prometheus-node-exporter curl; do
    if ! dpkg-query -W -f='${Status}' "${PKG}" 2>/dev/null | grep -q '^install ok installed$'; then
        NEED_PKGS+=("${PKG}")
    fi
done
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi
