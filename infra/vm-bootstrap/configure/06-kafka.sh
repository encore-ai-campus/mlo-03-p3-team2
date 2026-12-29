#!/usr/bin/env bash
# 역할: Kafka (KRaft 단일 노드) + Kafbat UI 1.5.1 설정
# 선택 환경변수:
#   VM_IP          (기본 경로의 인터페이스에서 자동 감지, 실패 시 ens33 사용)
#   NODE_ID        (기본: 1)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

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
log.dirs=/var/lib/kafka
offsets.topic.replication.factor=1
transaction.state.log.replication.factor=1
transaction.state.log.min.isr=1
share.coordinator.state.topic.replication.factor=1
share.coordinator.state.topic.min.isr=1
EOF

if [ ! -f /var/lib/kafka/meta.properties ]; then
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

echo ""
echo "Kafka 스택 설정 완료!"
echo "  - kafka     : $(systemctl is-active kafka) (${VM_IP}:9092)"
echo "  - kafbat-ui : $(systemctl is-active kafbat-ui) (http://${VM_IP}:8080)"
