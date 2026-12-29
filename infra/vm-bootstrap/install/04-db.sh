#!/usr/bin/env bash
# 역할: MariaDB 설치

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: db] MariaDB 설치"
echo "============================================================"

# 1. MariaDB 설치
echo "[1/1] mariadb-server 설치..."
apt-get update
apt-get install -y mariadb-server
