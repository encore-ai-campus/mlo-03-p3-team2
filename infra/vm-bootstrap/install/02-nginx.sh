#!/usr/bin/env bash
# 역할: Nginx 및 미디어 서빙 환경 설치

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: nginx] Nginx 및 미디어 서빙 환경 설치"
echo "============================================================"

# 1. Nginx, rsync(Jenkins 배포용), cifs-utils(쇼츠 SMB 마운트용) 설치
echo "[1/2] nginx, rsync, cifs-utils 설치..."
apt-get update
apt-get install -y nginx rsync cifs-utils

# 2. 웹 루트 및 미디어 디렉터리 생성
echo "[2/2] /var/www/html, /srv/media 디렉터리 생성..."
mkdir -p /var/www/html /srv/media/replays /srv/media/live-loops /srv/media/shorts
chmod 755 /var/www/html /srv/media /srv/media/replays /srv/media/live-loops
if ! mountpoint -q /srv/media/shorts; then
    chmod 755 /srv/media/shorts
fi
