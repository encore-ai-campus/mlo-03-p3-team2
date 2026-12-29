#!/usr/bin/env bash
# 역할: Kafka (KRaft 단일 노드) + Kafbat UI 1.5.1 설치
# 선택 환경변수:
#   KAFKA_VERSION  (기본: 4.4.0)
#   KAFKA_TGZ_URL  (기본: Apache 공식 다운로드 주소)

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
mkdir -p /var/lib/kafka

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
