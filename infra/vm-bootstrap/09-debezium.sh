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
    KAFKA_IP="${DEBEZIUM_KAFKA_IP:-192.168.0.180}"
    if [[ ! "$KAFKA_IP" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
        echo "[오류] DEBEZIUM_KAFKA_IP에 Kafka 서버의 IPv4 주소를 지정해 주세요."
        exit 1
    fi
    IFS=$'\t' read -r SKIP_NETWORKING BIND_ADDRESS <<< "$(mariadb -NBe 'SELECT @@global.skip_networking, @@global.bind_address')"
    if [[ "$SKIP_NETWORKING" != 0 ]] || {
        [[ -n "$BIND_ADDRESS" ]] && ! printf '%s\n' "${BIND_ADDRESS//,/$'\n'}" | grep -Ev '^[[:space:]]*(127\.[0-9.]+|::1|localhost)[[:space:]]*$' >/dev/null;
    }; then
        echo "[오류] MariaDB의 TCP 접속 및 원격 리스너 설정을 확인해 주세요."
        exit 1
    fi
    BINLOG_READY="SELECT @@global.log_bin AND @@global.server_id > 0 AND @@global.binlog_format = 'ROW' AND @@global.binlog_row_image = 'FULL' AND @@global.log_bin_compress = 0"
    if [[ "$(mariadb -NBe "$BINLOG_READY")" != 1 ]]; then
        SERVER_ID="$(mariadb -NBe 'SELECT GREATEST(@@global.server_id, 1)')"
        BINLOG="$(mariadb -NBe "SELECT COALESCE(NULLIF(@@global.log_bin_basename, ''), 'mariadb-bin')")"
        cat <<EOF > /etc/mysql/mariadb.conf.d/60-debezium.cnf
[mariadb]
server-id=${SERVER_ID}
log_bin=${BINLOG}
binlog_format=ROW
binlog_row_image=FULL
log_bin_compress=0
EOF
        systemctl restart mariadb
        [[ "$(mariadb -NBe "$BINLOG_READY")" == 1 ]]
    fi

    ACCOUNT="$(mariadb -NBe "SELECT Host FROM mysql.user WHERE User = 'debezium' AND Host IN ('${KAFKA_IP}', '%') ORDER BY Host = '${KAFKA_IP}' DESC LIMIT 1")"
    if [[ -z "$ACCOUNT" ]]; then
        set +x
        DB_PASSWORD="${DEBEZIUM_DB_PASSWORD:-}"
        if [[ -z "$DB_PASSWORD" ]] && [[ -t 0 ]]; then
            read -rsp "신규 Debezium DB 계정 비밀번호: " DB_PASSWORD
            printf '\n'
        fi
        if [[ -z "$DB_PASSWORD" ]]; then
            echo "[오류] 신규 계정 비밀번호를 입력하거나 DEBEZIUM_DB_PASSWORD 환경변수를 설정해 주세요."
            exit 1
        fi
        SQL_PASSWORD="${DB_PASSWORD//\'/\'\'}"
        mariadb <<EOF
SET SESSION sql_mode = 'NO_BACKSLASH_ESCAPES';
CREATE USER IF NOT EXISTS 'debezium'@'${KAFKA_IP}' IDENTIFIED BY '${SQL_PASSWORD}';
EOF
        unset DB_PASSWORD SQL_PASSWORD
        ACCOUNT="$KAFKA_IP"
    fi
    mariadb -e "GRANT SELECT, RELOAD, SHOW DATABASES, REPLICATION SLAVE, REPLICATION CLIENT ON *.* TO 'debezium'@'${ACCOUNT}';"
    echo "MariaDB binlog 및 Debezium 계정 준비 완료"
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

CONNECT_CONFIG="${KAFKA_HOME}/config/connect-debezium.properties"
CONNECT_UNIT=/etc/systemd/system/kafka-connect.service
if [[ -z "${VM_IP:-}" ]]; then
    DEFAULT_IF="$(ip -4 route show default | awk 'NR == 1 {for (i=1; i<NF; i++) if ($i == "dev") print $(i+1)}')"
    for IFACE in "${DEFAULT_IF}" ens33; do
        [[ -n "${IFACE}" ]] || continue
        VM_IP="$(ip -4 -o addr show dev "${IFACE}" scope global | awk 'NR == 1 {print $4}' | cut -d/ -f1)" || continue
        [[ -z "${VM_IP}" ]] || break
    done
fi
BOOTSTRAP_SERVERS="${KAFKA_BOOTSTRAP_SERVERS:-${VM_IP:-127.0.0.1}:9092}"
CONNECT_ADVERTISED_HOST="${KAFKA_CONNECT_ADVERTISED_HOST:-${VM_IP:-127.0.0.1}}"

if ! systemctl is-active --quiet kafka; then
    echo "[오류] 06-kafka.sh 기준의 Kafka 4.4.0이 실행 중이어야 합니다."
    exit 1
fi
if ! systemctl is-active --quiet kafka-connect && pgrep -f '[o]rg.apache.kafka.connect.cli.ConnectDistributed' >/dev/null; then
    echo "[오류] 수동으로 실행 중인 Connect 워커를 종료한 뒤 다시 실행해 주세요."
    exit 1
fi

if [[ ! -f "${PLUGIN_DIR}/${DEBEZIUM_ARTIFACT}.jar" ]]; then
    echo "[오류] Debezium 플러그인을 먼저 설치해 주세요."
    exit 1
fi

# Sink 설정이 이미 적용된 경우 플러그인 경로와 힙 설정 유지
HEAP_OPTS="-Xms256m -Xmx768m"
if [[ -f "${CONNECT_CONFIG}" ]] && grep -Fq "/etc/kafka/plugins/sink-plugins" "${CONNECT_CONFIG}"; then
    PLUGIN_ROOT+=",/etc/kafka/plugins/sink-plugins"
    if [[ -f "${CONNECT_UNIT}" ]]; then
        OLD_HEAP="$(sed -n 's/^Environment="KAFKA_HEAP_OPTS=\(.*\)"$/\1/p' "${CONNECT_UNIT}")"
        HEAP_OPTS="${OLD_HEAP:-${HEAP_OPTS}}"
    fi
fi

cat <<EOF > "${TMP_DIR}/connect.properties"
bootstrap.servers=${BOOTSTRAP_SERVERS}
group.id=cdc-connect-cluster
key.converter=org.apache.kafka.connect.json.JsonConverter
value.converter=org.apache.kafka.connect.json.JsonConverter
key.converter.schemas.enable=false
value.converter.schemas.enable=false
config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status
config.storage.replication.factor=1
offset.storage.replication.factor=1
status.storage.replication.factor=1
plugin.path=${PLUGIN_ROOT}
listeners=http://0.0.0.0:8083
rest.advertised.host.name=${CONNECT_ADVERTISED_HOST}
EOF

cat <<EOF > "${TMP_DIR}/kafka-connect.service"
[Unit]
Description=Kafka Connect distributed worker for Debezium
After=kafka.service
Requires=kafka.service

[Service]
Type=simple
WorkingDirectory=/etc/kafka
Environment=JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
Environment="KAFKA_HEAP_OPTS=${HEAP_OPTS}"
ExecStart=/etc/kafka/bin/connect-distributed.sh /etc/kafka/config/connect-debezium.properties
Restart=on-failure
RestartSec=5
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
EOF

if ! cmp -s "${TMP_DIR}/connect.properties" "${CONNECT_CONFIG}"; then
    install -m 0644 "${TMP_DIR}/connect.properties" "${CONNECT_CONFIG}"
fi
if ! cmp -s "${TMP_DIR}/kafka-connect.service" "${CONNECT_UNIT}"; then
    install -m 0644 "${TMP_DIR}/kafka-connect.service" "${CONNECT_UNIT}"
fi
systemctl daemon-reload
systemctl enable kafka-connect
systemctl restart kafka-connect

for (( ATTEMPT=0; ATTEMPT<30; ATTEMPT++ )); do
    if curl -fsS --max-time 2 http://127.0.0.1:8083/connector-plugins 2>/dev/null | grep -Fq 'io.debezium.connector.mariadb.MariaDbConnector'; then
        echo "Kafka Connect 및 Debezium MariaDB ${DEBEZIUM_VERSION} 준비 완료"
        exit 0
    fi
    sleep 2
done
echo "[오류] Connect 플러그인이 준비되지 않았습니다. journalctl -u kafka-connect에서 원인을 확인해 주세요."
exit 1
