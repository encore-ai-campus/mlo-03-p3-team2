#!/usr/bin/env bash
# 역할: Apache Hadoop 3.4.3 단일 마스터 + 워커 증설형 클러스터 설치 (.txt 기준 디폴트)
# 사용법:
#   sudo bash 12-hadoop.sh master
#   sudo bash 12-hadoop.sh worker
#   sudo bash 12-hadoop.sh gateway
#
# 주요 환경변수 (미지정 시 .txt 기본값 적용):
#   HADOOP_ROLE          : master | worker | gateway (기본: $1 또는 master)
#   HADOOP_VERSION       : 기본 3.4.3 (필요 시 3.5.0 등으로 변경 가능)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ROLE="${1:-${HADOOP_ROLE:-master}}"
case "${ROLE}" in
    master|worker|gateway) ;;
    *)
        echo "사용법: bash $0 [master|worker|gateway]"
        exit 1
        ;;
esac

JAVA_HOME_DIR="/usr/lib/jvm/java-17-openjdk-amd64"
HADOOP_HOME="/opt/hadoop"
HADOOP_DATA_DIR="${HADOOP_DATA_DIR:-/data/hadoop}"
HADOOP_VERSION="${HADOOP_VERSION:-3.4.3}"
HADOOP_TGZ_URL="${HADOOP_TGZ_URL:-https://downloads.apache.org/hadoop/common/hadoop-${HADOOP_VERSION}/hadoop-${HADOOP_VERSION}.tar.gz}"
HADOOP_FALLBACK_URL="https://archive.apache.org/dist/hadoop/common/hadoop-${HADOOP_VERSION}/hadoop-${HADOOP_VERSION}.tar.gz"

# 2. Java 17 및 필수 패키지 설치
echo "[2/7] openjdk-17-jdk 및 필수 패키지 설치..."
if [[ ! -d "${JAVA_HOME_DIR}" ]] || ! command -v wget >/dev/null || ! command -v rsync >/dev/null || ! command -v sshd >/dev/null; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y openjdk-17-jdk openssh-server openssh-client wget rsync
fi

if [[ ! -d "${JAVA_HOME_DIR}" ]]; then
    echo "[오류] JAVA_HOME(${JAVA_HOME_DIR})을 찾을 수 없습니다."
    exit 1
fi

# hadoop 사용자 생성
if ! id -u hadoop >/dev/null 2>&1; then
    useradd -m -s /bin/bash hadoop
fi

# 4. Hadoop 다운로드 및 설치 (/opt/hadoop)
echo "[4/7] Apache Hadoop ${HADOOP_VERSION} 설치 확인..."
if [[ ! -x "${HADOOP_HOME}/bin/hdfs" ]] || [[ ! -f "${HADOOP_HOME}/share/hadoop/common/hadoop-common-${HADOOP_VERSION}.jar" ]]; then
    TMP_DIR="$(mktemp -d)"
    trap 'rm -rf "${TMP_DIR}"' EXIT
    if ! wget --timeout=15 --tries=2 -qO "${TMP_DIR}/hadoop.tar.gz" "${HADOOP_TGZ_URL}"; then
        echo "  - 공식 다운로드 서버 실패 — Apache 보관 서버에서 다시 다운로드합니다..."
        wget --timeout=30 --tries=2 -qO "${TMP_DIR}/hadoop.tar.gz" "${HADOOP_FALLBACK_URL}"
    fi
    tar -xzf "${TMP_DIR}/hadoop.tar.gz" -C "${TMP_DIR}"
    EXTRACTED_DIR="${TMP_DIR}/hadoop-${HADOOP_VERSION}"
    [[ -x "${EXTRACTED_DIR}/bin/hdfs" ]]
    if [[ -d "${HADOOP_HOME}" ]]; then
        mv "${HADOOP_HOME}" "${HADOOP_HOME}.bak.$(date +%Y%m%d%H%M%S)"
    fi
    mv "${EXTRACTED_DIR}" "${HADOOP_HOME}"
fi
chown -R hadoop:hadoop "${HADOOP_HOME}"

# 5. 환경변수 설정 (/etc/profile.d/hadoop.sh 및 /home/hadoop/.bashrc)
echo "[5/7] 환경변수 설정 (/etc/profile.d/hadoop.sh)..."
cat <<EOF > /etc/profile.d/hadoop.sh
export JAVA_HOME=${JAVA_HOME_DIR}
export HADOOP_HOME=${HADOOP_HOME}
export HADOOP_INSTALL=\$HADOOP_HOME
export HADOOP_CONF_DIR=\$HADOOP_HOME/etc/hadoop
export HADOOP_COMMON_HOME=\$HADOOP_HOME
export HADOOP_HDFS_HOME=\$HADOOP_HOME
export HADOOP_YARN_HOME=\$HADOOP_HOME
export HADOOP_MAPRED_HOME=\$HADOOP_HOME
export PATH=\$PATH:\$HADOOP_HOME/bin:\$HADOOP_HOME/sbin
EOF
chmod 0644 /etc/profile.d/hadoop.sh

BASHRC_LINE='[ -f /etc/profile.d/hadoop.sh ] && . /etc/profile.d/hadoop.sh'
if ! grep -Fqx "${BASHRC_LINE}" /home/hadoop/.bashrc; then
    printf '\n%s\n' "${BASHRC_LINE}" >> /home/hadoop/.bashrc
    chown hadoop:hadoop /home/hadoop/.bashrc
fi

# 데이터 디렉터리 준비
if [[ "${ROLE}" == "master" ]]; then
    mkdir -p "${HADOOP_DATA_DIR}/namenode" "${HADOOP_DATA_DIR}/tmp"
elif [[ "${ROLE}" == "worker" ]]; then
    mkdir -p "${HADOOP_DATA_DIR}/datanode" "${HADOOP_DATA_DIR}/tmp"
else
    mkdir -p "${HADOOP_DATA_DIR}/tmp"
fi
chown -R hadoop:hadoop "${HADOOP_DATA_DIR}"
