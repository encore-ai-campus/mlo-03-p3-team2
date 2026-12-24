#!/usr/bin/env bash
# 역할: ZooKeeper + Kafka 3.9.2 + Kafbat UI 1.5.1 설치 (단일 노드 기준)
# 참고: 수업 문서 01. 카프카 서버 설치.txt
# 선택 환경변수:
#   VM_IP          (필수 권장 — advertised.listeners에 사용, 미지정 시 ens33 IP 자동 감지)
#   BROKER_ID      (기본: 1)
#   ZK_HOST        (기본: 127.0.0.1)
#   KAFKA_TGZ_URL  (기본: http://192.168.0.100:8888/01.%20doc/08.%20Kafka%20%ea%b8%b0%eb%b0%98%20%ec%8b%a4%ec%8b%9c%ea%b0%84%20%eb%a9%94%ec%8b%9c%ec%a7%95/%ec%8b%a4%ec%8a%b5/kafka_2.13%2d3.9.2.tgz)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

VM_IP="${VM_IP:-$(ip -4 -o addr show ens33 | awk '{print $4}' | cut -d/ -f1)}"
BROKER_ID="${BROKER_ID:-1}"
ZK_HOST="${ZK_HOST:-127.0.0.1}"
KAFKA_TGZ_URL="${KAFKA_TGZ_URL:-http://192.168.0.100:8888/01.%20doc/08.%20Kafka%20%ea%b8%b0%eb%b0%98%20%ec%8b%a4%ec%8b%9c%ea%b0%84%20%eb%a9%94%ec%8b%9c%ec%a7%95/%ec%8b%a4%ec%8a%b5/kafka_2.13%2d3.9.2.tgz}"
KAFKA_FALLBACK_URL="https://archive.apache.org/dist/kafka/3.9.2/kafka_2.13-3.9.2.tgz"

echo "============================================================"
echo "  [역할: kafka] ZooKeeper + Kafka 3.9.2 + Kafbat UI 1.5.1"
echo "  IP=${VM_IP} | broker.id=${BROKER_ID} | ZK=${ZK_HOST}:2181"
echo "============================================================"

# 1. Java 17 (ZooKeeper/Kafka) 및 Java 25 (Kafbat UI) 설치
echo "[1/5] openjdk-17-jdk, openjdk-25-jdk, wget 설치..."
apt-get update
apt-get install -y openjdk-17-jdk openjdk-25-jdk wget

# 2. Kafka 3.9.2 다운로드 및 /etc/zookeeper, /etc/kafka 배치
echo "[2/5] kafka_2.13-3.9.2.tgz 다운로드 및 압축 해제..."
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT
if ! wget --timeout=5 --tries=2 -qO "${TMP_DIR}/kafka.tgz" "${KAFKA_TGZ_URL}"; then
    echo "  - 내부 서버(${KAFKA_TGZ_URL}) 접속 불가 — Apache 공식 미러로 대체 다운로드합니다..."
    wget -qO "${TMP_DIR}/kafka.tgz" "${KAFKA_FALLBACK_URL}"
fi
tar -zxf "${TMP_DIR}/kafka.tgz" -C "${TMP_DIR}"
EXTRACTED_DIR="$(find "${TMP_DIR}" -maxdepth 1 -type d -name 'kafka_*' | head -n 1)"

if [ ! -d /etc/zookeeper ]; then
    cp -a "${EXTRACTED_DIR}" /etc/zookeeper
fi
if [ ! -d /etc/kafka ]; then
    cp -a "${EXTRACTED_DIR}" /etc/kafka
fi

# 3. ZooKeeper 영구 데이터 디렉터리 및 서비스 등록
echo "[3/5] zookeeper.service 등록 및 실행..."
mkdir -p /var/lib/zookeeper /var/lib/kafka
sed -i -E "s|^#?[[:space:]]*dataDir=.*|dataDir=/var/lib/zookeeper|" /etc/zookeeper/config/zookeeper.properties

cat <<'EOF' > /etc/systemd/system/zookeeper.service
[Unit]
Description=Apache ZooKeeper
Documentation=https://zookeeper.apache.org/doc/r3.8.8/
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
Group=root
Environment=JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
Environment=ZK_SERVER_HEAP=512
ExecStart=/etc/zookeeper/bin/zookeeper-server-start.sh /etc/zookeeper/config/zookeeper.properties
Restart=on-failure
RestartSec=5
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
EOF

# 4. Kafka server.properties 설정 및 서비스 등록
echo "[4/5] Kafka server.properties 설정 및 kafka.service 등록..."
PROP="/etc/kafka/config/server.properties"
sed -i -E "s|^#?[[:space:]]*broker\.id=.*|broker.id=${BROKER_ID}|" "${PROP}"
sed -i -E "s|^#?[[:space:]]*log\.dirs=.*|log.dirs=/var/lib/kafka|" "${PROP}"
sed -i -E "s|^#?[[:space:]]*listeners=.*|listeners=PLAINTEXT://:9092|" "${PROP}"
sed -i -E "s|^#?[[:space:]]*advertised\.listeners=.*|advertised.listeners=PLAINTEXT://${VM_IP}:9092|" "${PROP}"
sed -i -E "s|^#?[[:space:]]*zookeeper\.connect=.*|zookeeper.connect=${ZK_HOST}:2181|" "${PROP}"

cat <<'EOF' > /etc/systemd/system/kafka.service
[Unit]
Description=Apache Kafka broker (ZooKeeper mode)
Documentation=https://kafka.apache.org/39/
After=network-online.target zookeeper.service

[Service]
Type=simple
User=root
Group=root
Environment=JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
ExecStart=/etc/kafka/bin/kafka-server-start.sh /etc/kafka/config/server.properties
Restart=on-failure
RestartSec=5
LimitNOFILE=100000
TimeoutStopSec=120
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
EOF

# 5. Kafbat UI 1.5.1 설치 및 서비스 등록
echo "[5/5] Kafbat UI 1.5.1 설치 및 kafbat-ui.service 등록..."
if [ ! -f /etc/kafka/api-v1.5.1.jar ]; then
    wget -qO /etc/kafka/api-v1.5.1.jar.tmp \
        https://github.com/kafbat/kafka-ui/releases/download/v1.5.1/api-v1.5.1.jar
    mv /etc/kafka/api-v1.5.1.jar.tmp /etc/kafka/api-v1.5.1.jar
fi

mkdir -p /etc/kafbat
cat <<EOF > /etc/kafbat/config.yml
kafka:
  clusters:
    - name: kafka
      bootstrap-servers: ${VM_IP}:9092

server:
  port: 8080
EOF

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
ExecStart=/usr/lib/jvm/java-25-openjdk-amd64/bin/java -Xms256m -Xmx512m -Dspring.config.additional-location=/etc/kafbat/config.yml --add-opens java.rmi/javax.rmi.ssl=ALL-UNNAMED -jar /etc/kafka/api-v1.5.1.jar
Restart=on-failure
RestartSec=5
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now zookeeper
sleep 3
systemctl enable --now kafka
sleep 3
systemctl enable --now kafbat-ui

echo ""
echo "Kafka 스택 설치 완료!"
echo "  - zookeeper : $(systemctl is-active zookeeper)"
echo "  - kafka     : $(systemctl is-active kafka) (${VM_IP}:9092)"
echo "  - kafbat-ui : $(systemctl is-active kafbat-ui) (http://${VM_IP}:8080)"
