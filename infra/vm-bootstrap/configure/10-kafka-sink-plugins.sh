#!/usr/bin/env bash
# 역할: Kafka Connect Sink 플러그인 설정 및 등록 확인
# 사전 조건: 06-kafka.sh(Kafka 4.4.0) 및 09-debezium.sh connect(kafka-connect.service) 설치 완료
# 선택 환경변수:
#   MONGO_SINK_VERSION (기본: 3.2.0)
#   ES_SINK_VERSION    (기본: 16.0.1)
#   CONNECT_HEAP_OPTS  (선택: 예 "-Xms512m -Xmx1536m", 미지정 시 기존 kafka-connect.service 힙 유지)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" != 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

KAFKA_HOME=/etc/kafka
CONNECT_CONFIG="${KAFKA_HOME}/config/connect-debezium.properties"
CONNECT_UNIT=/etc/systemd/system/kafka-connect.service
SINK_PLUGIN_ROOT="${KAFKA_HOME}/plugins/sink-plugins"

MONGO_SINK_VERSION="${MONGO_SINK_VERSION:-3.2.0}"
ES_SINK_VERSION="${ES_SINK_VERSION:-16.0.1}"
CONNECT_HEAP_OPTS="${CONNECT_HEAP_OPTS:-}"

if [[ ! -f "${CONNECT_CONFIG}" || ! -f "${CONNECT_UNIT}" ]] || ! systemctl is-active --quiet kafka; then
    echo "[오류] 먼저 06-kafka.sh와 09-debezium.sh connect를 실행해 Kafka와 Kafka Connect를 준비해 주세요."
    exit 1
fi

# 3. connect-debezium.properties의 plugin.path에 SINK_PLUGIN_ROOT 추가 (멱등)
echo "[3/4] Kafka Connect plugin.path 반영..."
CURRENT_PLUGIN_PATH="$(grep -E '^plugin\.path=' "${CONNECT_CONFIG}" | tail -n 1 | cut -d= -f2- || true)"
if [[ -z "${CURRENT_PLUGIN_PATH}" ]]; then
    echo "plugin.path=${SINK_PLUGIN_ROOT}" >> "${CONNECT_CONFIG}"
elif [[ ",${CURRENT_PLUGIN_PATH}," != *",${SINK_PLUGIN_ROOT},"* ]]; then
    NEW_PLUGIN_PATH="${CURRENT_PLUGIN_PATH},${SINK_PLUGIN_ROOT}"
    sed -i "s|^plugin\.path=.*|plugin.path=${NEW_PLUGIN_PATH}|" "${CONNECT_CONFIG}"
fi

# 선택: CONNECT_HEAP_OPTS가 전달된 경우에만 kafka-connect.service 힙 크기 조정
if [[ -n "${CONNECT_HEAP_OPTS}" ]]; then
    DESIRED_HEAP_LINE="Environment=\"KAFKA_HEAP_OPTS=${CONNECT_HEAP_OPTS}\""
    if ! grep -Fqx "${DESIRED_HEAP_LINE}" "${CONNECT_UNIT}"; then
        sed -i "s|^Environment=\"KAFKA_HEAP_OPTS=.*|${DESIRED_HEAP_LINE}|" "${CONNECT_UNIT}"
    fi
fi

# 4. Kafka Connect 재시작 및 3개 플러그인(Debezium + Mongo + ES) 등록 확인
echo "[4/4] kafka-connect 기동 및 플러그인 등록 확인..."
systemctl daemon-reload
systemctl enable kafka-connect
systemctl restart kafka-connect

for (( ATTEMPT=0; ATTEMPT<30; ATTEMPT++ )); do
    PLUGINS_JSON="$(curl -fsS --max-time 2 http://127.0.0.1:8083/connector-plugins 2>/dev/null || true)"
    if printf '%s' "${PLUGINS_JSON}" | grep -Fq 'io.debezium.connector.mariadb.MariaDbConnector' \
        && printf '%s' "${PLUGINS_JSON}" | grep -Fq 'com.mongodb.kafka.connect.MongoSinkConnector' \
        && printf '%s' "${PLUGINS_JSON}" | grep -Fq 'io.confluent.connect.elasticsearch.ElasticsearchSinkConnector'; then
        echo ""
        echo "Kafka Connect Sink 플러그인 준비 완료!"
        echo "  - Debezium MariaDB Source : 확인"
        echo "  - MongoDB Sink (${MONGO_SINK_VERSION})   : 확인"
        echo "  - Confluent ES Sink (${ES_SINK_VERSION}): 확인"
        exit 0
    fi
    sleep 2
done

echo "[오류] Sink 플러그인 등록을 확인할 수 없습니다. journalctl -u kafka-connect에서 원인을 확인해 주세요."
exit 1
