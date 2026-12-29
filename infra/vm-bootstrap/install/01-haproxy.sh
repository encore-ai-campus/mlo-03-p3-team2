#!/usr/bin/env bash
# 역할: HAProxy 및 블루-그린 배포 환경 설치
# 참고: infra/haproxy/haproxy.cfg, infra/jenkins/switch.sh

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: haproxy] HAProxy 및 블루-그린 배포 환경 설치"
echo "============================================================"

# 1. HAProxy 및 전환 스크립트용 Python 3 설치
echo "[1/3] haproxy 설치..."
apt-get update
apt-get install -y haproxy python3

# 2. Jenkins 배포용 그룹(haproxy-deploy) 및 계정(deploy) 생성
echo "[2/3] haproxy-deploy 그룹 및 deploy 계정 준비..."
if ! getent group haproxy-deploy >/dev/null; then
    groupadd haproxy-deploy
fi
if ! id -u deploy >/dev/null 2>&1; then
    useradd -m -s /bin/bash -G haproxy-deploy deploy
else
    usermod -aG haproxy-deploy deploy
fi

# 3. 블루-그린 맵 디렉터리 생성
echo "[3/3] /etc/haproxy/deploy-maps 및 certs 디렉터리 준비..."
mkdir -p /etc/haproxy/deploy-maps /etc/haproxy/certs /var/lib/haproxy
