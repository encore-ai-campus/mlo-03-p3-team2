#!/usr/bin/env bash
# 역할: FastAPI (Python 3.14) 설치
# 참고: 수업 배포 가이드(deadsnakes PPA) 및 infra/jenkins/backend/Jenkinsfile

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: fastapi] FastAPI (Python 3.14) 설치"
echo "============================================================"

# 1. Python 3.14 설치 (deadsnakes PPA)
echo "[1/1] Python 3.14 설치..."
apt-get update
apt-get install -y software-properties-common curl
add-apt-repository -y ppa:deadsnakes/ppa
apt-get update
apt-get install -y python3.14 python3.14-venv python3.14-dev
