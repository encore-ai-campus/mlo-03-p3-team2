#!/usr/bin/env bash
# 역할: Kafka Connect(09-debezium.sh)에 MongoDB Sink(3.2.0) + Confluent Elasticsearch Sink(16.0.1, ES 8.x/9.x 지원) 플러그인 설치 및 등록 확인
# 사전 조건: 06-kafka.sh(Kafka 4.4.0) 및 09-debezium.sh connect(kafka-connect.service) 설치 완료
# 선택 환경변수:
#   MONGO_SINK_VERSION (기본: 3.2.0)
#   ES_SINK_VERSION    (기본: 16.0.1)
#   CONNECT_HEAP_OPTS  (선택: 예 "-Xms512m -Xmx1536m", 미지정 시 기존 kafka-connect.service 힙 유지)
#   ES_CA_CERT_PATH (기본: 빈 값, 예: /tmp/vm-bootstrap/http_ca.crt, 지정 시 ES Sink SSL 신뢰 저장소 생성)
#   ES_TRUSTSTORE_PATH (기본: /etc/kafka/config/es-truststore.jks)
#   ES_TRUSTSTORE_PASSWORD (기본: 빈 값, ES_CA_CERT_PATH 지정 시 필수)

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

CONNECT_CONFIG="${KAFKA_HOME}/config/connect-debezium.properties"
CONNECT_UNIT=/etc/systemd/system/kafka-connect.service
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

# 선택: ES Sink SSL 신뢰 저장소 생성
ES_CA_CERT_PATH="${ES_CA_CERT_PATH:-}"
ES_TRUSTSTORE_PATH="${ES_TRUSTSTORE_PATH:-/etc/kafka/config/es-truststore.jks}"
if [[ -n "${ES_CA_CERT_PATH}" ]]; then
    if [[ ! -f "${ES_CA_CERT_PATH}" ]]; then
        echo "[오류] ES_CA_CERT_PATH에 지정한 CA 인증서 파일을 찾을 수 없습니다." >&2
        exit 1
    fi
    if [[ -z "${ES_TRUSTSTORE_PASSWORD:-}" ]]; then
        echo "[오류] ES_CA_CERT_PATH 지정 시 ES_TRUSTSTORE_PASSWORD를 설정해 주세요." >&2
        exit 1
    fi

    KEYTOOL=/usr/lib/jvm/java-17-openjdk-amd64/bin/keytool
    if [[ ! -x "${KEYTOOL}" ]] && ! KEYTOOL="$(command -v keytool)"; then
        echo "[오류] 신뢰 저장소 생성에 필요한 keytool을 찾을 수 없습니다." >&2
        exit 1
    fi
    "${KEYTOOL}" -importcert -noprompt -alias es-ca -file "${ES_CA_CERT_PATH}" \
        -storetype JKS -keystore "${TMP_DIR}/es-truststore.jks" \
        -storepass:env ES_TRUSTSTORE_PASSWORD

    # 대상과 같은 디렉터리에서 이름을 바꿔 원자적으로 교체
    STAGED_JKS="$(mktemp "${ES_TRUSTSTORE_PATH}.XXXXXX")"
    trap 'rm -f -- "${STAGED_JKS}"; rm -rf -- "${TMP_DIR}"' EXIT
    install -m 644 "${TMP_DIR}/es-truststore.jks" "${STAGED_JKS}"
    mv -fT -- "${STAGED_JKS}" "${ES_TRUSTSTORE_PATH}"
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
