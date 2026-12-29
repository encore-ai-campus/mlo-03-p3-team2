#!/usr/bin/env bash
# 역할: Elasticsearch 설정
# 선택 환경변수:
#   ES_PASSWORD (선택: 지정 시 elastic 계정 비밀번호 동기화)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ES_PASSWORD="${ES_PASSWORD:-}"

echo "============================================================"
echo "  [역할: es] Elasticsearch 설정"
echo "============================================================"

systemctl enable elasticsearch.service
systemctl restart elasticsearch.service

# 선택: elastic 비밀번호 동기화
if [ -n "${ES_PASSWORD}" ]; then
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

echo ""
echo "Elasticsearch 설정 완료: $(systemctl is-active elasticsearch.service)"
if [ -z "${ES_PASSWORD}" ]; then
    echo "  - 다음 단계: elastic 비밀번호 설정"
    echo "    /usr/share/elasticsearch/bin/elasticsearch-reset-password -u elastic -i"
fi
echo "  - 확인:"
echo "    curl --cacert /etc/elasticsearch/certs/http_ca.crt -u elastic https://localhost:9200"
