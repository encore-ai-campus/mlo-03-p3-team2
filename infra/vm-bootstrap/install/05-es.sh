#!/usr/bin/env bash
# 역할: Elasticsearch 설치
# 참고: 수업 문서 01. ElasticSearch 설치.txt
# 선택 환경변수:
#   ES_VERSION  (기본: 9.6.0)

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
