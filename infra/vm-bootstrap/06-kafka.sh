#!/usr/bin/env bash
# 역할: Kafka (KRaft 단일 노드) + Kafbat UI 1.5.1 설치 및 설정
# 선택 환경변수:
#   KAFKA_VERSION  (기본: 4.4.0)
#   KAFKA_TGZ_URL  (기본: Apache 공식 다운로드 주소)
#   VM_IP          (기본 경로의 인터페이스에서 자동 감지, 실패 시 ens33 사용)
#   NODE_ID        (기본: 1)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

KAFKA_VERSION="${KAFKA_VERSION:-4.4.0}"
KAFKA_TGZ_URL="${KAFKA_TGZ_URL:-https://downloads.apache.org/kafka/${KAFKA_VERSION}/kafka_2.13-${KAFKA_VERSION}.tgz}"
KAFKA_FALLBACK_URL="https://archive.apache.org/dist/kafka/${KAFKA_VERSION}/kafka_2.13-${KAFKA_VERSION}.tgz"

echo "============================================================"
echo "  [역할: kafka] Kafka ${KAFKA_VERSION} (KRaft 단일 노드) + Kafbat UI 1.5.1"
echo "============================================================"

# 1. Java 17 (Kafka) 및 Java 25 (Kafbat UI) 설치
echo "[1/4] openjdk-17-jdk, openjdk-25-jdk, wget 설치..."
apt-get update
apt-get install -y openjdk-17-jdk openjdk-25-jdk wget

# 2. 실행 파일이 없거나 버전이 다르면 기존 설치를 백업하고 교체
echo "[2/4] Kafka ${KAFKA_VERSION} 설치 확인..."
if [ ! -x /etc/kafka/bin/kafka-server-start.sh ] || [ ! -f "/etc/kafka/libs/kafka_2.13-${KAFKA_VERSION}.jar" ]; then
    TMP_DIR="$(mktemp -d)"
    trap 'rm -rf "${TMP_DIR}"' EXIT
    if ! wget --timeout=10 --tries=2 -qO "${TMP_DIR}/kafka.tgz" "${KAFKA_TGZ_URL}"; then
        echo "  - 다운로드 실패 — Apache 보관 서버에서 다시 다운로드합니다..."
        wget -qO "${TMP_DIR}/kafka.tgz" "${KAFKA_FALLBACK_URL}"
    fi
    tar -zxf "${TMP_DIR}/kafka.tgz" -C "${TMP_DIR}"
    EXTRACTED_DIR="${TMP_DIR}/kafka_2.13-${KAFKA_VERSION}"
    [ -x "${EXTRACTED_DIR}/bin/kafka-server-start.sh" ]
    if [ -d /etc/kafka ]; then
        mv /etc/kafka "/etc/kafka.bak.$(date +%Y%m%d%H%M%S)"
    fi
    mv "${EXTRACTED_DIR}" /etc/kafka
fi
KAFKA_DATA_DIR="${KAFKA_DATA_DIR:-/var/lib/kafka}"
mkdir -p "${KAFKA_DATA_DIR}"

# 3. Kafka 서비스 등록
echo "[3/4] kafka.service 등록..."
cat <<'EOF' > /etc/systemd/system/kafka.service
[Unit]
Description=Apache Kafka broker and controller (KRaft)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
Group=root
Environment=JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
Environment="KAFKA_HEAP_OPTS=-Xms512M -Xmx1G"
ExecStart=/etc/kafka/bin/kafka-server-start.sh /etc/kafka/config/server.properties
Restart=on-failure
RestartSec=5
LimitNOFILE=100000
TimeoutStopSec=120
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
EOF

# 4. Kafbat UI 1.5.1 설치 및 서비스 등록
echo "[4/4] Kafbat UI 1.5.1 설치 및 kafbat-ui.service 등록..."
mkdir -p /etc/kafbat
if [ ! -f /etc/kafbat/api-v1.5.1.jar ]; then
    wget -qO /etc/kafbat/api-v1.5.1.jar.tmp \
        https://github.com/kafbat/kafka-ui/releases/download/v1.5.1/api-v1.5.1.jar
    mv /etc/kafbat/api-v1.5.1.jar.tmp /etc/kafbat/api-v1.5.1.jar
fi

cat <<'EOF' > /etc/systemd/system/kafbat-ui.service
[Unit]
Description=kafbat UI (Kafka web UI)
Documentation=https://ui.docs.kafbat.io/
After=network-online.target kafka.service
Wants=network-online.target

[Service]
Type=simple
User=root
Group=root
ExecStart=/usr/lib/jvm/java-25-openjdk-amd64/bin/java -Xms256m -Xmx512m -Dspring.config.additional-location=/etc/kafbat/config.yml --add-opens java.rmi/javax.rmi.ssl=ALL-UNNAMED -jar /etc/kafbat/api-v1.5.1.jar
Restart=on-failure
RestartSec=5
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
EOF

if [ -z "${VM_IP:-}" ]; then
    DEFAULT_IF="$(ip -4 route show default | awk 'NR == 1 {for (i=1; i<NF; i++) if ($i == "dev") print $(i+1)}')"
    for IFACE in "${DEFAULT_IF}" ens33; do
        [ -n "${IFACE}" ] || continue
        VM_IP="$(ip -4 -o addr show dev "${IFACE}" scope global | awk 'NR == 1 {print $4}' | cut -d/ -f1)" || continue
        [ -z "${VM_IP}" ] || break
    done
    if [ -z "${VM_IP:-}" ]; then
        echo "[오류] IP 주소를 감지할 수 없습니다. VM_IP를 지정해 주세요."
        exit 1
    fi
fi
NODE_ID="${NODE_ID:-1}"

echo "============================================================"
echo "  [역할: kafka] Kafka (KRaft 단일 노드) + Kafbat UI 1.5.1 설정"
echo "============================================================"

echo "  IP=${VM_IP} | node.id=${NODE_ID}"

export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64

# 1. 단일 노드에서 브로커와 컨트롤러를 함께 실행
echo "[1/1] KRaft 설정 및 저장소 초기화 확인..."
cat <<EOF > /etc/kafka/config/server.properties
process.roles=broker,controller
node.id=${NODE_ID}
controller.quorum.bootstrap.servers=127.0.0.1:9093
listeners=PLAINTEXT://0.0.0.0:9092,CONTROLLER://127.0.0.1:9093
inter.broker.listener.name=PLAINTEXT
advertised.listeners=PLAINTEXT://${VM_IP}:9092
controller.listener.names=CONTROLLER
listener.security.protocol.map=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
log.dirs=${KAFKA_DATA_DIR}
offsets.topic.replication.factor=1
transaction.state.log.replication.factor=1
transaction.state.log.min.isr=1
share.coordinator.state.topic.replication.factor=1
share.coordinator.state.topic.min.isr=1
EOF

if [ ! -f "${KAFKA_DATA_DIR}/meta.properties" ]; then
    CLUSTER_ID="$(/etc/kafka/bin/kafka-storage.sh random-uuid)"
    /etc/kafka/bin/kafka-storage.sh format --standalone -t "$CLUSTER_ID" -c /etc/kafka/config/server.properties
fi

cat <<EOF > /etc/kafbat/config.yml
kafka:
  clusters:
    - name: kafka
      bootstrap-servers: ${VM_IP}:9092

server:
  port: 8080
EOF

systemctl daemon-reload
systemctl enable kafka kafbat-ui
systemctl restart kafka
systemctl restart kafbat-ui

INSTALL_EXPORTER="${INSTALL_EXPORTER:-true}"
KAFKA_EXPORTER_VERSION="${KAFKA_EXPORTER_VERSION:-1.8.0}"
if [ "$INSTALL_EXPORTER" = true ]; then
    apt-get install -y curl
    (
        tmp="$(mktemp -d)"
        trap 'rm -rf "$tmp"' EXIT
        archive="kafka_exporter-${KAFKA_EXPORTER_VERSION}.linux-amd64"
        curl -fsSL --retry 3 "https://github.com/danielqsj/kafka_exporter/releases/download/v${KAFKA_EXPORTER_VERSION}/${archive}.tar.gz" \
            | tar -xz -C "$tmp" "${archive}/kafka_exporter"
        install -m 755 "$tmp/${archive}/kafka_exporter" /usr/local/bin/kafka_exporter
    )

    cat > /etc/systemd/system/kafka-exporter.service <<'EOF'
[Unit]
Description=Prometheus kafka exporter
After=network.target kafka.service

[Service]
ExecStart=/usr/local/bin/kafka_exporter --kafka.server=127.0.0.1:9092 --web.listen-address=:9308
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    systemctl enable kafka-exporter.service
    systemctl restart kafka-exporter.service
    systemctl is-active --quiet kafka-exporter.service
fi

echo ""
echo "Kafka 스택 설정 완료!"
echo "  - kafka     : $(systemctl is-active kafka) (${VM_IP}:9092)"
echo "  - kafbat-ui : $(systemctl is-active kafbat-ui) (http://${VM_IP}:8080)"
