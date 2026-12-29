#!/usr/bin/env bash
# 역할: MongoDB 8.0 설치
# 참고: 수업 문서 서비스 프로젝트 배포.txt (Ubuntu 24.04 noble 기준)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: mongo] MongoDB 8.0 설치"
echo "============================================================"

# 1. MongoDB 8.0 APT 저장소 추가 및 설치
echo "[1/1] mongodb-org 8.0 설치..."
apt-get update
apt-get install -y curl gnupg
curl -fsSL https://www.mongodb.org/static/pgp/server-8.0.asc \
    | gpg --dearmor --yes -o /usr/share/keyrings/mongodb-server-8.0.gpg
echo "deb [ arch=amd64,arm64 signed-by=/usr/share/keyrings/mongodb-server-8.0.gpg ] https://repo.mongodb.org/apt/ubuntu noble/mongodb-org/8.0 multiverse" \
    > /etc/apt/sources.list.d/mongodb-org-8.0.list
apt-get update
apt-get install -y mongodb-org
