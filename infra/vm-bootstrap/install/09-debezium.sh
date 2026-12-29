#!/usr/bin/env bash
# 역할: db 모드는 MariaDB CDC를 준비하고, connect 모드는 Kafka 4.4.0에 Debezium 3.8.0.Final을 설치한다.
# 모드: 첫 번째 인자 또는 DEBEZIUM_MODE (기본: connect)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

MODE="${1:-${DEBEZIUM_MODE:-connect}}"
if [[ "$#" -gt 1 || ( "$MODE" != db && "$MODE" != connect ) ]]; then
    echo "사용법: bash $0 [db|connect]"
    exit 1
fi
if [[ "$(id -u)" != 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

if [[ "$MODE" == db ]]; then
    if ! command -v mariadb >/dev/null; then
        echo "[오류] 먼저 MariaDB를 설치해 주세요."
        exit 1
    fi
    exit 0
fi

KAFKA_HOME=/etc/kafka
DEBEZIUM_VERSION=3.8.0.Final
DEBEZIUM_ARTIFACT="debezium-connector-mariadb-${DEBEZIUM_VERSION}"
PLUGIN_ROOT="${KAFKA_HOME}/plugins/debezium-${DEBEZIUM_VERSION}"
PLUGIN_DIR="${PLUGIN_ROOT}/debezium-connector-mariadb"

if [[ ! -x "${KAFKA_HOME}/bin/connect-distributed.sh" || ! -f "${KAFKA_HOME}/libs/kafka_2.13-4.4.0.jar" ]]; then
    echo "[오류] 06-kafka.sh 기준의 Kafka 4.4.0이 설치되어 있어야 합니다."
    exit 1
fi

if ! command -v mariadb >/dev/null || ! command -v curl >/dev/null; then
    apt-get update
    apt-get install -y mariadb-client curl
fi

mkdir -p "${PLUGIN_ROOT}"
TMP_DIR="$(mktemp -d "${KAFKA_HOME}/plugins/.debezium.XXXXXX")"
trap 'rm -rf -- "${TMP_DIR}"' EXIT
if [[ ! -f "${PLUGIN_DIR}/${DEBEZIUM_ARTIFACT}.jar" ]]; then
    curl -fsSL --retry 2 --connect-timeout 10 --max-time 180 -o "${TMP_DIR}/plugin.tar.gz" \
        "https://repo.maven.apache.org/maven2/io/debezium/debezium-connector-mariadb/${DEBEZIUM_VERSION}/${DEBEZIUM_ARTIFACT}-plugin.tar.gz"
    tar -xzf "${TMP_DIR}/plugin.tar.gz" -C "${TMP_DIR}" --no-same-owner
    [[ -f "${TMP_DIR}/debezium-connector-mariadb/${DEBEZIUM_ARTIFACT}.jar" ]]
    mv -T "${TMP_DIR}/debezium-connector-mariadb" "${PLUGIN_DIR}"
fi
