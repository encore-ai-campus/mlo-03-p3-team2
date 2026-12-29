#!/usr/bin/env bash
# 역할: MinIO 오브젝트 스토리지 설치
# 선택 환경변수:
#   MINIO_VERSION       (기본: latest)
#   MINIO_REINSTALL     (기본: false, true 지정 시 /usr/local/bin/minio 재빌드)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

MINIO_VERSION="${MINIO_VERSION:-latest}"
MINIO_REINSTALL="${MINIO_REINSTALL:-false}"

echo "============================================================"
echo "  [역할: minio] MinIO 오브젝트 스토리지 설치"
echo "============================================================"

# 1. Go 설치 및 MinIO 바이너리 빌드/설치
echo "[1/2] golang-go 및 MinIO(${MINIO_VERSION}) 바이너리 설치 확인..."
if [ ! -x /usr/local/bin/minio ] || [ "${MINIO_REINSTALL}" = "true" ]; then
    apt-get update
    apt-get install -y golang-go
    go install -v "github.com/minio/minio@${MINIO_VERSION}"
    install -m 755 "$(go env GOPATH)/bin/minio" /usr/local/bin/minio
else
    echo "  - 기존 /usr/local/bin/minio 바이너리 확인 완료 (재설치 생략)"
fi

# 2. MinIO 시스템 계정 준비
echo "[2/2] minio-user 그룹 및 계정 준비..."
if ! getent group minio-user >/dev/null; then
    groupadd --system minio-user
fi
if ! id -u minio-user >/dev/null 2>&1; then
    useradd --system --gid minio-user --no-create-home --shell /usr/sbin/nologin minio-user
fi
