#!/usr/bin/env bash
# 역할: Apache ZooKeeper 3.9.7 설치 (기본: master-01 단독 실행)
# 사용법:
#   sudo bash 15-zookeeper.sh
#
# 주요 환경변수:
#   ZK_USER        : 실행 계정 (기본: hadoop 계정이 있으면 hadoop, 없으면 zookeeper)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ZK_VERSION="${ZK_VERSION:-3.9.7}"
ZK_DIR="/opt/apache-zookeeper-${ZK_VERSION}-bin"
ZOOKEEPER_HOME="/opt/zookeeper"
ZK_DATA_DIR="${ZK_DATA_DIR:-/data/zookeeper}"
ZK_LOG_DIR="${ZK_LOG_DIR:-/var/log/zookeeper}"

ZK_MIRROR_URL="${ZK_TGZ_URL:-https://mirror.navercorp.com/apache/zookeeper/zookeeper-${ZK_VERSION}/apache-zookeeper-${ZK_VERSION}-bin.tar.gz}"
ZK_OFFICIAL_URL="https://downloads.apache.org/zookeeper/zookeeper-${ZK_VERSION}/apache-zookeeper-${ZK_VERSION}-bin.tar.gz"
ZK_ARCHIVE_URL="https://archive.apache.org/dist/zookeeper/zookeeper-${ZK_VERSION}/apache-zookeeper-${ZK_VERSION}-bin.tar.gz"

if id -u hadoop >/dev/null 2>&1; then
    ZK_USER="${ZK_USER:-hadoop}"
else
    ZK_USER="${ZK_USER:-zookeeper}"
fi

# 1. 필수 패키지 및 실행 계정 확인
echo "[1/5] 필수 패키지 및 실행 계정 확인..."
NEED_PKGS=()
for PKG in openjdk-17-jdk-headless wget netcat-openbsd; do
    if ! dpkg-query -W -f='${Status}' "${PKG}" 2>/dev/null | grep -q '^install ok installed$'; then
        NEED_PKGS+=("${PKG}")
    fi
done
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi
if ! id -u "${ZK_USER}" >/dev/null 2>&1; then
    useradd --system --user-group --no-create-home --shell /usr/sbin/nologin "${ZK_USER}"
fi

# 2. ZooKeeper 다운로드 및 설치 (/opt/zookeeper)
echo "[2/5] Apache ZooKeeper ${ZK_VERSION} 설치 확인..."
if [[ ! -x "${ZK_DIR}/bin/zkServer.sh" ]]; then
    TMP_DIR="$(mktemp -d)"
    trap 'rm -rf -- "${TMP_DIR}"' EXIT
    if ! wget --timeout=15 --tries=2 -qO "${TMP_DIR}/zookeeper.tgz" "${ZK_MIRROR_URL}"; then
        echo "  - Naver 미러 실패 — Apache 공식 서버에서 다운로드합니다..."
        if ! wget --timeout=15 --tries=2 -qO "${TMP_DIR}/zookeeper.tgz" "${ZK_OFFICIAL_URL}"; then
            echo "  - 공식 서버 실패 — Apache 보관 서버에서 다운로드합니다..."
            wget --timeout=30 --tries=2 -qO "${TMP_DIR}/zookeeper.tgz" "${ZK_ARCHIVE_URL}"
        fi
    fi
    tar -xzf "${TMP_DIR}/zookeeper.tgz" -C /opt
    [[ -x "${ZK_DIR}/bin/zkServer.sh" ]]
fi
ln -sfn "${ZK_DIR}" "${ZOOKEEPER_HOME}"
chown -R "${ZK_USER}:${ZK_USER}" "${ZK_DIR}"
chown -h "${ZK_USER}:${ZK_USER}" "${ZOOKEEPER_HOME}"
install -d -o "${ZK_USER}" -g "${ZK_USER}" "${ZK_DATA_DIR}" "${ZK_LOG_DIR}"

# 3. 환경변수 설정
echo "[3/5] 환경변수 설정 (/etc/profile.d/zookeeper.sh)..."
cat <<EOF > /etc/profile.d/zookeeper.sh
export ZOOKEEPER_HOME=${ZOOKEEPER_HOME}
export PATH=\$PATH:\$ZOOKEEPER_HOME/bin
EOF
chmod 0644 /etc/profile.d/zookeeper.sh
