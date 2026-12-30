#!/usr/bin/env bash
# 역할: HAProxy 및 블루-그린 배포 환경 설치 및 설정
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

echo "============================================================"
echo "  [역할: haproxy] HAProxy 및 블루-그린 배포 환경 설정"
echo "============================================================"

# 1. 기존 배포 색상을 유지하고 없는 맵만 초기화
echo "[1/2] 블루-그린 맵 초기화..."
if [ ! -f /etc/haproxy/deploy-maps/backend.map ]; then
    echo "active blue" > /etc/haproxy/deploy-maps/backend.map
fi
if [ ! -f /etc/haproxy/deploy-maps/frontend.map ]; then
    echo "active blue" > /etc/haproxy/deploy-maps/frontend.map
fi
chown -R root:haproxy-deploy /etc/haproxy/deploy-maps
chmod 775 /etc/haproxy/deploy-maps
chmod 664 /etc/haproxy/deploy-maps/*.map

# 2. 저장소 haproxy.cfg 복사 (bootstrap-vm.ps1이 함께 전송한 경우)
echo "[2/2] haproxy.cfg 반영..."
if [ -f /tmp/vm-bootstrap/haproxy.cfg ]; then
    if ! cmp -s /tmp/vm-bootstrap/haproxy.cfg /etc/haproxy/haproxy.cfg; then
        cp /etc/haproxy/haproxy.cfg /etc/haproxy/haproxy.cfg.bak.$(date +%Y%m%d%H%M%S) 2>/dev/null || true
        cp /tmp/vm-bootstrap/haproxy.cfg /etc/haproxy/haproxy.cfg
    fi
fi

systemctl enable haproxy

if [ -f /etc/haproxy/certs/cert-list.txt ]; then
    haproxy -c -f /etc/haproxy/haproxy.cfg
    systemctl restart haproxy
    echo "HAProxy 기동 완료: $(systemctl is-active haproxy)"
else
    echo ""
    echo "[안내] SSL 인증서(/etc/haproxy/certs/cert-list.txt 및 *.pem)가 아직 없어 HAProxy를 시작하지 않았습니다."
    echo "       인증서를 /etc/haproxy/certs/에 복사한 뒤 아래 명령으로 검증·시작하세요:"
    echo "       haproxy -c -f /etc/haproxy/haproxy.cfg && systemctl restart haproxy"
fi
