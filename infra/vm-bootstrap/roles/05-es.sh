#!/usr/bin/env bash
# 역할: Elasticsearch 9.6.0 + analysis-nori (+ 선택 Kibana 9.6.0) 설치
# 참고: 수업 문서 01. ElasticSearch 설치.txt
# 선택 환경변수:
#   ES_VERSION     (기본: 9.6.0)
#   KIBANA_INSTALL (기본: false, true 설정 시 Kibana도 함께 설치)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ES_VERSION="${ES_VERSION:-9.6.0}"
KIBANA_INSTALL="${KIBANA_INSTALL:-false}"

echo "============================================================"
echo "  [역할: es] Elasticsearch ${ES_VERSION} + analysis-nori 설치"
echo "============================================================"

# 1. Elastic 9.x APT 저장소 추가
echo "[1/4] Elastic 9.x 저장소 추가..."
apt-get update
apt-get install -y curl gnupg apt-transport-https
curl -fsSL https://artifacts.elastic.co/GPG-KEY-elasticsearch \
    | gpg --dearmor --yes -o /usr/share/keyrings/elasticsearch-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/elasticsearch-keyring.gpg] https://artifacts.elastic.co/packages/9.x/apt stable main" \
    > /etc/apt/sources.list.d/elastic-9.x.list
apt-get update

# 2. Elasticsearch 설치 및 기동
echo "[2/4] elasticsearch=${ES_VERSION} 설치..."
apt-get install -y "elasticsearch=${ES_VERSION}"
systemctl enable --now elasticsearch.service

# 3. 한국어 형태소 분석기(analysis-nori) 플러그인 설치
echo "[3/4] analysis-nori 플러그인 설치..."
if ! /usr/share/elasticsearch/bin/elasticsearch-plugin list | grep -qx "analysis-nori"; then
    /usr/share/elasticsearch/bin/elasticsearch-plugin install --batch analysis-nori
    systemctl restart elasticsearch.service
fi

# 4. 선택: Kibana 설치
if [ "${KIBANA_INSTALL}" = "true" ]; then
    echo "[4/4] kibana=${ES_VERSION} 설치..."
    apt-get install -y "kibana=${ES_VERSION}"
    sed -i -E 's|^#?[[:space:]]*server\.host:.*|server.host: "0.0.0.0"|' /etc/kibana/kibana.yml
    systemctl enable --now kibana.service
else
    echo "[4/4] Kibana 설치 생략 (KIBANA_INSTALL=true로 활성화 가능)"
fi

echo ""
echo "Elasticsearch 설치 완료: $(systemctl is-active elasticsearch.service)"
echo "  - 다음 단계: elastic 비밀번호 설정"
echo "    /usr/share/elasticsearch/bin/elasticsearch-reset-password -u elastic -i"
echo "  - 확인:"
echo "    curl --cacert /etc/elasticsearch/certs/http_ca.crt -u elastic https://localhost:9200"
