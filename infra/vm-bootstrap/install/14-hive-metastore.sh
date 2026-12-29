#!/usr/bin/env bash
# 역할: Apache Hive Standalone Metastore 4.1.0 설치 및 Spark 연동
# 사전 조건: 12-hadoop.sh로 Hadoop 설치, client는 13-spark.sh gateway까지 설치
# 사용법:
#   sudo bash 14-hive-metastore.sh server   # gw-01(또는 전용 메타 노드): Metastore + 로컬 MariaDB
#   sudo bash 14-hive-metastore.sh client   # gw-01: Spark 클라이언트 설정
#
# 주요 환경변수:
#   HIVE_ROLE             : server | client (기본: $1 또는 server)
#   HIVE_DB_HOST          : 기본 127.0.0.1 (외부 DB는 DB 및 계정 사전 준비)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ROLE="${1:-${HIVE_ROLE:-server}}"
case "${ROLE}" in
    server|client) ;;
    *)
        echo "사용법: bash $0 [server|client]"
        exit 1
        ;;
esac

HADOOP_HOME="/opt/hadoop"
HADOOP_CONF_DIR="${HADOOP_HOME}/etc/hadoop"
SPARK_HOME="/opt/spark"
HIVE_METASTORE_VERSION="${HIVE_METASTORE_VERSION:-4.1.0}"
HIVE_HOME="/opt/hive-metastore"
HIVE_DIR="/opt/apache-hive-metastore-${HIVE_METASTORE_VERSION}-bin"
HIVE_DB_HOST="${HIVE_DB_HOST:-127.0.0.1}"
MARIADB_JDBC_VERSION="${MARIADB_JDBC_VERSION:-3.5.11}"
HIVE_METASTORE_TGZ_URL="${HIVE_METASTORE_TGZ_URL:-https://archive.apache.org/dist/hive/hive-standalone-metastore-${HIVE_METASTORE_VERSION}/hive-standalone-metastore-${HIVE_METASTORE_VERSION}-bin.tar.gz}"
MARIADB_JDBC_URL="${MARIADB_JDBC_URL:-https://repo1.maven.org/maven2/org/mariadb/jdbc/mariadb-java-client/${MARIADB_JDBC_VERSION}/mariadb-java-client-${MARIADB_JDBC_VERSION}.jar}"

if [[ ! -d "${HADOOP_CONF_DIR}" ]] || ! id -u hadoop >/dev/null 2>&1; then
    echo "[오류] 먼저 12-hadoop.sh로 Hadoop과 hadoop 계정을 설치해 주세요."
    exit 1
fi

if [[ "${ROLE}" == "client" && ! -d "${SPARK_HOME}/conf" ]]; then
    echo "[오류] 먼저 13-spark.sh gateway로 Spark를 설치해 주세요."
    exit 1
fi

LOCAL_DB=false
if [[ "${HIVE_DB_HOST}" == "127.0.0.1" || "${HIVE_DB_HOST}" == "localhost" ]]; then
    LOCAL_DB=true
fi

# 자동 감지 전에 python3 설치 확인
NEED_PKGS=()
command -v python3 >/dev/null || NEED_PKGS+=(python3)
if [[ "${ROLE}" == "server" ]]; then
    command -v wget >/dev/null || NEED_PKGS+=(wget)
    if [[ "${LOCAL_DB}" == "true" ]] && ! command -v mariadbd >/dev/null; then
        NEED_PKGS+=(mariadb-server)
    fi
fi
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi

if [[ "${ROLE}" == "client" ]]; then
    echo "Spark Hive 클라이언트 설치 준비 완료!"
    exit 0
fi

# 2. Metastore 및 MariaDB JDBC 드라이버 설치
echo "[2/6] Hive Metastore 및 JDBC 드라이버 설치 확인..."
TMP_DIR="$(mktemp -d)"
trap 'rm -rf -- "${TMP_DIR}"' EXIT
if [[ ! -x "${HIVE_DIR}/bin/start-metastore" ]]; then
    wget --timeout=30 --tries=2 -qO "${TMP_DIR}/metastore.tgz" "${HIVE_METASTORE_TGZ_URL}"
    tar -xzf "${TMP_DIR}/metastore.tgz" -C /opt
    [[ -x "${HIVE_DIR}/bin/start-metastore" ]]
fi
ln -sfn "${HIVE_DIR}" "${HIVE_HOME}"
JDBC_JAR="${HIVE_HOME}/lib/mariadb-java-client-${MARIADB_JDBC_VERSION}.jar"
if [[ ! -s "${JDBC_JAR}" ]]; then
    wget --timeout=30 --tries=2 -qO "${TMP_DIR}/jdbc.jar" "${MARIADB_JDBC_URL}"
    install -m 0644 "${TMP_DIR}/jdbc.jar" "${JDBC_JAR}"
fi
chown -R hadoop:hadoop "${HIVE_DIR}"
chown -h hadoop:hadoop "${HIVE_HOME}"
