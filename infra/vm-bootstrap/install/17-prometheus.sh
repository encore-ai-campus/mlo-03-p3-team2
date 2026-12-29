#!/usr/bin/env bash
# 역할: Prometheus 및 Grafana 설치
# 사용법:
#   sudo bash 17-prometheus.sh

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

# 1. 필수 패키지 확인 및 설치
echo "[1/5] 필수 패키지 확인 및 설치..."
NEED_PKGS=()
for PKG in prometheus curl wget apt-transport-https software-properties-common gpg; do
    if ! dpkg-query -W -f='${Status}' "${PKG}" 2>/dev/null | grep -q '^install ok installed$'; then
        NEED_PKGS+=("${PKG}")
    fi
done
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi

# 2. Grafana OSS 저장소 등록 및 설치
echo "[2/5] Grafana OSS 저장소 등록 및 설치..."
if [[ ! -s /usr/share/keyrings/grafana.key ]]; then
    curl -fsSL https://packages.grafana.com/gpg.key | gpg --dearmor --batch --yes -o /usr/share/keyrings/grafana.key
    chmod 0644 /usr/share/keyrings/grafana.key
fi
if [[ ! -s /etc/apt/sources.list.d/grafana.list ]]; then
    echo "deb [signed-by=/usr/share/keyrings/grafana.key] https://apt.grafana.com stable main" > /etc/apt/sources.list.d/grafana.list
fi
apt-get -o DPkg::Lock::Timeout=120 update
apt-get -o DPkg::Lock::Timeout=120 install -y grafana
