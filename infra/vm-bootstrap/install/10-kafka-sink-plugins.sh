#!/usr/bin/env bash
# 역할: Kafka Connect(09-debezium.sh)에 MongoDB Sink(3.2.0) + Confluent Elasticsearch Sink(16.0.1, ES 8.x/9.x 지원) 플러그인 설치
# 선택 환경변수:
#   MONGO_SINK_VERSION (기본: 3.2.0)
#   ES_SINK_VERSION    (기본: 16.0.1)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" != 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

KAFKA_HOME=/etc/kafka
SINK_PLUGIN_ROOT="${KAFKA_HOME}/plugins/sink-plugins"

MONGO_SINK_VERSION="${MONGO_SINK_VERSION:-3.2.0}"
ES_SINK_VERSION="${ES_SINK_VERSION:-16.0.1}"

MONGO_PLUGIN_DIR="${SINK_PLUGIN_ROOT}/mongodb-kafka-sink"
MONGO_JAR_NAME="mongo-kafka-connect-${MONGO_SINK_VERSION}-all.jar"
MONGO_JAR_PATH="${MONGO_PLUGIN_DIR}/${MONGO_JAR_NAME}"
MONGO_JAR_URL="https://repo1.maven.org/maven2/org/mongodb/kafka/mongo-kafka-connect/${MONGO_SINK_VERSION}/${MONGO_JAR_NAME}"

ES_PLUGIN_DIR="${SINK_PLUGIN_ROOT}/confluent-es-sink-${ES_SINK_VERSION}"
ES_ZIP_URL="https://api.hub.confluent.io/api/plugins/confluentinc/kafka-connect-elasticsearch/versions/${ES_SINK_VERSION}/archive"

echo "============================================================"
echo "  [역할: kafka-sink] Kafka Connect Sink 플러그인 설치"
echo "  MongoDB Sink=${MONGO_SINK_VERSION} | Confluent ES Sink=${ES_SINK_VERSION}"
echo "============================================================"

if ! command -v curl >/dev/null || ! command -v unzip >/dev/null; then
    apt-get update
    apt-get install -y curl unzip
fi

mkdir -p "${SINK_PLUGIN_ROOT}"
TMP_DIR="$(mktemp -d "${KAFKA_HOME}/plugins/.sink-plugins.XXXXXX")"
trap 'rm -rf -- "${TMP_DIR}"' EXIT

# 1. MongoDB 공식 Kafka Sink Connector (-all.jar)
echo "[1/4] MongoDB Kafka Sink Connector ${MONGO_SINK_VERSION} 확인..."
if [[ ! -f "${MONGO_JAR_PATH}" ]]; then
    curl -fsSL --retry 2 --connect-timeout 10 --max-time 180 \
        -o "${TMP_DIR}/${MONGO_JAR_NAME}" "${MONGO_JAR_URL}"
    mkdir -p "${MONGO_PLUGIN_DIR}"
    rm -f "${MONGO_PLUGIN_DIR}"/mongo-kafka-connect-*-all.jar
    mv "${TMP_DIR}/${MONGO_JAR_NAME}" "${MONGO_JAR_PATH}"
    chmod 0644 "${MONGO_JAR_PATH}"
fi

# 2. Confluent Elasticsearch Sink Connector (16.x: ES 8.x/9.x 공식 지원)
echo "[2/4] Confluent Elasticsearch Sink Connector ${ES_SINK_VERSION} 확인..."
if [[ ! -d "${ES_PLUGIN_DIR}/lib" ]]; then
    curl -fsSL --retry 2 --connect-timeout 10 --max-time 240 \
        -o "${TMP_DIR}/es-sink.zip" "${ES_ZIP_URL}"
    mkdir -p "${TMP_DIR}/es-unzip"
    unzip -q "${TMP_DIR}/es-sink.zip" -d "${TMP_DIR}/es-unzip"

    EXTRACTED_DIR="$(find "${TMP_DIR}/es-unzip" -mindepth 1 -maxdepth 2 -type d -name 'confluentinc-kafka-connect-elasticsearch-*' | head -n 1)"
    if [[ -z "${EXTRACTED_DIR}" || ! -d "${EXTRACTED_DIR}/lib" ]]; then
        echo "[오류] 압축 해제된 Confluent ES Sink 디렉터리(lib/)를 찾을 수 없습니다."
        exit 1
    fi

    rm -rf "${SINK_PLUGIN_ROOT}"/confluent-es-sink-*
    mv -T "${EXTRACTED_DIR}" "${ES_PLUGIN_DIR}"
fi
