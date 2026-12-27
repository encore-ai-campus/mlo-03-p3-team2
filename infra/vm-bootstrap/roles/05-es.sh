#!/usr/bin/env bash
# 역할: Elasticsearch 9.6.0 + analysis-nori + Logstash (Kibana 선택) 설치
# 참고: 수업 문서 01. ElasticSearch 설치.txt
# 선택 환경변수:
#   ES_VERSION     (기본: 9.6.0)
#   KIBANA_INSTALL (기본: false, true 설정 시 Kibana도 함께 설치)
#   LOGSTASH_INSTALL   (기본: true)
#   LOGSTASH_HTTP_PORT (기본: 8088)
#   LOGSTASH_INDEX     (기본: enshora-logs-%{+YYYY.MM.dd})
#   ES_PASSWORD        (elastic 비밀번호 — 미지정 시 파이프라인 설정과 기동 생략)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ES_VERSION="${ES_VERSION:-9.6.0}"
KIBANA_INSTALL="${KIBANA_INSTALL:-false}"
LOGSTASH_INSTALL="${LOGSTASH_INSTALL:-true}"
LOGSTASH_HTTP_PORT="${LOGSTASH_HTTP_PORT:-8088}"
LOGSTASH_INDEX=${LOGSTASH_INDEX:-'enshora-logs-%{+YYYY.MM.dd}'}
ES_PASSWORD="${ES_PASSWORD:-}"

echo "============================================================"
echo "  [역할: es] Elasticsearch ${ES_VERSION} + analysis-nori 설치"
echo "============================================================"

# 1. Elastic 9.x APT 저장소 추가
echo "[1/5] Elastic 9.x 저장소 추가..."
apt-get update
apt-get install -y curl gnupg apt-transport-https
curl -fsSL https://artifacts.elastic.co/GPG-KEY-elasticsearch \
    | gpg --dearmor --yes -o /usr/share/keyrings/elasticsearch-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/elasticsearch-keyring.gpg] https://artifacts.elastic.co/packages/9.x/apt stable main" \
    > /etc/apt/sources.list.d/elastic-9.x.list
apt-get update

# 2. Elasticsearch 설치 및 기동
echo "[2/5] elasticsearch=${ES_VERSION} 설치..."
apt-get install -y "elasticsearch=${ES_VERSION}"
systemctl enable --now elasticsearch.service

# 3. 한국어 형태소 분석기(analysis-nori) 플러그인 설치
echo "[3/5] analysis-nori 플러그인 설치..."
if ! /usr/share/elasticsearch/bin/elasticsearch-plugin list | grep -qx "analysis-nori"; then
    /usr/share/elasticsearch/bin/elasticsearch-plugin install --batch analysis-nori
    systemctl restart elasticsearch.service
fi

# 4. 선택: Kibana 설치
if [ "${KIBANA_INSTALL}" = "true" ]; then
    echo "[4/5] kibana=${ES_VERSION} 설치..."
    apt-get install -y "kibana=${ES_VERSION}"
    sed -i -E 's|^#?[[:space:]]*server\.host:.*|server.host: "0.0.0.0"|' /etc/kibana/kibana.yml
    systemctl enable --now kibana.service
else
    echo "[4/5] Kibana 설치 생략 (KIBANA_INSTALL=true로 활성화 가능)"
fi

# 5. Logstash 설치 및 Elasticsearch TLS 연결 설정
if [ "${LOGSTASH_INSTALL}" = "true" ]; then
    echo "[5/5] Logstash 설치..."
    if apt-cache madison logstash | awk '{print $3}' | grep -Fx "1:${ES_VERSION}-1" > /dev/null; then
        apt-get install -y "logstash=1:${ES_VERSION}-1"
    else
        echo "  - 지정한 패키지 버전이 없어 저장소 기본 버전으로 설치합니다."
        apt-get install -y logstash
    fi
    apt-get clean

    sed -i -E 's/^-Xms.*/-Xms512m/; s/^-Xmx.*/-Xmx512m/' /etc/logstash/jvm.options
    ES_CA=/etc/elasticsearch/certs/http_ca.crt
    install -D -o logstash -g logstash -m 640 "${ES_CA}" /etc/logstash/certs/http_ca.crt

    if [ -n "${ES_PASSWORD}" ]; then
        # 인증 정보가 명령행에 노출되지 않도록 헤더를 표준 입력으로 전달
        ES_URL=https://127.0.0.1:9200
        AUTH_STATUS=$(printf 'Authorization: Basic %s\n' "$(printf 'elastic:%s' "${ES_PASSWORD}" | base64 -w 0)" \
            | curl -sS --cacert "${ES_CA}" -H @- -o /dev/null -w '%{http_code}' "${ES_URL}/_security/_authenticate")
        if [ "${AUTH_STATUS}" = "401" ]; then
            echo "  - elastic 비밀번호를 재설정합니다."
            printf 'y\n%s\n%s\n' "${ES_PASSWORD}" "${ES_PASSWORD}" \
                | /usr/share/elasticsearch/bin/elasticsearch-reset-password --url "${ES_URL}" -u elastic -i
        elif [ "${AUTH_STATUS}" != "200" ]; then
            echo "[오류] Elasticsearch 인증 확인 실패 (HTTP ${AUTH_STATUS})"
            exit 1
        fi

        # 비밀번호는 Logstash 키 저장소에 보관
        KEYSTORE=/usr/share/logstash/bin/logstash-keystore
        if [ ! -f /etc/logstash/logstash.keystore ]; then
            printf 'y\n' | "${KEYSTORE}" --path.settings /etc/logstash create
        fi
        "${KEYSTORE}" --path.settings /etc/logstash remove ES_PASSWORD >/dev/null 2>&1 || true
        printf '%s\n' "${ES_PASSWORD}" | "${KEYSTORE}" --path.settings /etc/logstash add ES_PASSWORD --stdin
        chown logstash:logstash /etc/logstash/logstash.keystore
        chmod 600 /etc/logstash/logstash.keystore

        install -o logstash -g logstash -m 640 /dev/stdin /etc/logstash/conf.d/es-ingest.conf <<EOF
input {
  http {
    host => "0.0.0.0"
    port => ${LOGSTASH_HTTP_PORT}
    codec => "json"
  }
}
output {
  elasticsearch {
    hosts => ["${ES_URL}"]
    index => "${LOGSTASH_INDEX}"
    user => "elastic"
    password => "\${ES_PASSWORD}"
    ssl_enabled => true
    ssl_certificate_authorities => ["/etc/logstash/certs/http_ca.crt"]
    data_stream => false
  }
}
EOF
        systemctl enable logstash.service
        systemctl restart logstash.service
    else
        echo "  - [안내] ES_PASSWORD가 없어 Logstash 파이프라인 설정과 기동을 생략했습니다."
        echo "    root 셸에서 다음 명령으로 비밀번호를 입력한 뒤 이 스크립트를 다시 실행하세요."
        echo "    read -rsp 'elastic 비밀번호: ' ES_PASSWORD && export ES_PASSWORD"
        echo "    또는 /etc/logstash/conf.d/es-ingest.conf를 직접 작성한 뒤 다음 명령을 실행하세요."
        echo "    systemctl enable --now logstash.service"
    fi
else
    echo "[5/5] Logstash 설치 생략 (LOGSTASH_INSTALL=true로 활성화 가능)"
    apt-get clean
fi

echo ""
echo "Elasticsearch 설치 완료: $(systemctl is-active elasticsearch.service)"
if [ "${LOGSTASH_INSTALL}" != "true" ]; then
    echo "  - 다음 단계: elastic 비밀번호 설정"
    echo "    /usr/share/elasticsearch/bin/elasticsearch-reset-password -u elastic -i"
fi
echo "  - 확인:"
echo "    curl --cacert /etc/elasticsearch/certs/http_ca.crt -u elastic https://localhost:9200"
