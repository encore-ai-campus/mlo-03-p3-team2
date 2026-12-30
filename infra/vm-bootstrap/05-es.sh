#!/usr/bin/env bash
# 역할: Elasticsearch 설치 및 설정
# 참고: 수업 문서 01. ElasticSearch 설치.txt
# 선택 환경변수:
#   ES_VERSION  (기본: 9.6.0)
#   ES_PASSWORD (선택: 지정 시 elastic 계정 비밀번호 동기화)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ES_VERSION="${ES_VERSION:-9.6.0}"

echo "============================================================"
echo "  [역할: es] Elasticsearch ${ES_VERSION} + analysis-nori 단독 설치"
echo "============================================================"

# 1. Elastic 9.x APT 저장소 추가
echo "[1/3] Elastic 9.x 저장소 추가..."
apt-get update
apt-get install -y curl gnupg apt-transport-https
curl -fsSL https://artifacts.elastic.co/GPG-KEY-elasticsearch \
    | gpg --dearmor --yes -o /usr/share/keyrings/elasticsearch-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/elasticsearch-keyring.gpg] https://artifacts.elastic.co/packages/9.x/apt stable main" \
    > /etc/apt/sources.list.d/elastic-9.x.list
apt-get update

# 2. Elasticsearch 설치
echo "[2/3] elasticsearch=${ES_VERSION} 설치..."
apt-get install -y "elasticsearch=${ES_VERSION}"
apt-get clean

# 3. 한국어 형태소 분석기(analysis-nori) 플러그인 설치
echo "[3/3] analysis-nori 플러그인 설치..."
if ! /usr/share/elasticsearch/bin/elasticsearch-plugin list | grep -qx "analysis-nori"; then
    /usr/share/elasticsearch/bin/elasticsearch-plugin install --batch analysis-nori
fi

ES_PASSWORD="${ES_PASSWORD:-}"

echo "============================================================"
echo "  [역할: es] Elasticsearch 설정"
echo "============================================================"

systemctl enable elasticsearch.service
systemctl restart elasticsearch.service

# 선택: elastic 비밀번호 동기화
if [ -n "${ES_PASSWORD}" ] && [ "${ES_USER:-elastic}" = elastic ]; then
    ES_CA=/etc/elasticsearch/certs/http_ca.crt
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
fi

INSTALL_EXPORTER="${INSTALL_EXPORTER:-true}"
ES_EXPORTER_VERSION="${ES_EXPORTER_VERSION:-1.8.0}"
if [ "$INSTALL_EXPORTER" = true ]; then
    apt-get install -y python3
    (
        tmp="$(mktemp -d)"
        trap 'rm -rf "$tmp"' EXIT
        archive="elasticsearch_exporter-${ES_EXPORTER_VERSION}.linux-amd64"
        curl -fsSL --retry 3 "https://github.com/prometheus-community/elasticsearch_exporter/releases/download/v${ES_EXPORTER_VERSION}/${archive}.tar.gz" \
            | tar -xz -C "$tmp" "${archive}/elasticsearch_exporter"
        install -m 755 "$tmp/${archive}/elasticsearch_exporter" /usr/local/bin/elasticsearch_exporter
    )

    tls_flag="--es.ssl-skip-verify"
    if [ -f /etc/elasticsearch/certs/http_ca.crt ]; then
        tls_flag="--es.ca=/etc/elasticsearch/certs/http_ca.crt"
    fi
    cat > /etc/systemd/system/elasticsearch-exporter.service <<EOF
[Unit]
Description=Prometheus elasticsearch exporter
After=network.target elasticsearch.service

[Service]
EnvironmentFile=/etc/default/elasticsearch-exporter
ExecStart=/usr/local/bin/elasticsearch_exporter --es.uri=https://127.0.0.1:9200 ${tls_flag} --es.all --web.listen-address=:9114
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    if [ -n "${ES_PASSWORD}" ]; then
        install -m 600 /dev/null /etc/default/elasticsearch-exporter
        ES_USERNAME="${ES_USER:-elastic}" ES_PASSWORD="${ES_PASSWORD}" python3 - <<'PY' > /etc/default/elasticsearch-exporter
import os

for key in ("ES_USERNAME", "ES_PASSWORD"):
    value = os.environ[key].replace("\\", "\\\\").replace('"', '\\"')
    print(f'{key}="{value}"')
PY
        systemctl enable elasticsearch-exporter.service
        systemctl restart elasticsearch-exporter.service
    else
        echo "[안내] elastic 비밀번호 설정 후 /etc/default/elasticsearch-exporter (권한 600)에 ES_USERNAME과 ES_PASSWORD를 지정하고 systemctl enable --now elasticsearch-exporter.service를 실행하세요."
    fi
fi

echo ""
echo "Elasticsearch 설정 완료: $(systemctl is-active elasticsearch.service)"
if [ -z "${ES_PASSWORD}" ]; then
    echo "  - 다음 단계: elastic 비밀번호 설정"
    echo "    /usr/share/elasticsearch/bin/elasticsearch-reset-password -u elastic -i"
fi
echo "  - 확인:"
echo "    curl --cacert /etc/elasticsearch/certs/http_ca.crt -u elastic https://localhost:9200"
