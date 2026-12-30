#!/usr/bin/env bash
# 역할: [설정 적용] Grafana 포트 · Prometheus 데이터소스 · 4계층 대시보드 프로비저닝 및 기동
# 사용법:
#   sudo bash configure/18-grafana.sh
#
# 주요 환경변수:
#   GRAFANA_PORT       : Grafana HTTP 포트 (기본: 3000)
#   PROMETHEUS_URL     : Prometheus 주소 (기본: http://127.0.0.1:9090)
#   PROMETHEUS_DS_UID  : Grafana Prometheus 데이터소스 UID (기본: bg7hzghzaibcwd)

set -euo pipefail

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

GRAFANA_PORT="${GRAFANA_PORT:-3000}"
PROMETHEUS_URL="${PROMETHEUS_URL:-http://127.0.0.1:9090}"
PROMETHEUS_DS_UID="${PROMETHEUS_DS_UID:-bg7hzghzaibcwd}"

if [[ ! "${GRAFANA_PORT}" =~ ^[0-9]{1,5}$ ]] || (( 10#${GRAFANA_PORT} < 1 || 10#${GRAFANA_PORT} > 65535 )); then
    echo "[오류] GRAFANA_PORT는 1~65535 사이의 숫자로 지정해 주세요."
    exit 1
fi

if ! systemctl cat grafana-server.service >/dev/null 2>&1 || ! command -v curl >/dev/null; then
    echo "[오류] grafana-server 또는 curl이 없습니다. install/18-grafana.sh를 먼저 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: grafana] Grafana 설정 및 대시보드 프로비저닝"
echo "============================================================"

# 1. Grafana 포트 설정
echo "[1/4] Grafana 포트 설정 (:${GRAFANA_PORT})..."
mkdir -p /etc/systemd/system/grafana-server.service.d
cat <<EOF > /etc/systemd/system/grafana-server.service.d/port.conf
[Service]
Environment="GF_SERVER_HTTP_PORT=${GRAFANA_PORT}"
EOF

# 2. Prometheus 데이터소스 및 대시보드 프로비저닝
echo "[2/4] Prometheus 데이터소스 및 대시보드 프로비저닝..."
mkdir -p /etc/grafana/provisioning/datasources
cat <<EOF > /etc/grafana/provisioning/datasources/prometheus.yml
apiVersion: 1
datasources:
  - name: prometheus
    uid: ${PROMETHEUS_DS_UID}
    type: prometheus
    access: proxy
    url: ${PROMETHEUS_URL}
    isDefault: true
    editable: true
EOF

DASH_COUNT=0
for JSON_FILE in /tmp/vm-bootstrap/01-service-slo-red.json \
                 /tmp/vm-bootstrap/02-data-mlops-pipeline.json \
                 /tmp/vm-bootstrap/03-datastore.json \
                 /tmp/vm-bootstrap/04-host-deep-dive-use.json; do
    if [[ -f "${JSON_FILE}" ]]; then
        install -d -o grafana -g grafana -m 0755 /var/lib/grafana/dashboards/team02
        install -o grafana -g grafana -m 0644 "${JSON_FILE}" "/var/lib/grafana/dashboards/team02/$(basename "${JSON_FILE}")"
        DASH_COUNT=$((DASH_COUNT + 1))
    fi
done

if (( DASH_COUNT > 0 )); then
    mkdir -p /etc/grafana/provisioning/dashboards
    cat <<EOF > /etc/grafana/provisioning/dashboards/enshora-team02.yml
apiVersion: 1
providers:
  - name: EnshoraTeam02
    folder: team02
    type: file
    disableDeletion: false
    editable: true
    options:
      path: /var/lib/grafana/dashboards/team02
EOF
    echo "  - 프로비저닝된 대시보드: ${DASH_COUNT}개 (/var/lib/grafana/dashboards/team02)"
fi

# 3. systemd 서비스 기동 및 방화벽 설정
echo "[3/4] grafana-server.service 기동 및 방화벽 설정..."
systemctl daemon-reload
systemctl enable grafana-server
systemctl restart grafana-server

if command -v ufw >/dev/null && LC_ALL=C ufw status | grep -q '^Status: active$'; then
    ufw allow "${GRAFANA_PORT}/tcp"
fi

# 4. 서비스 응답 확인
echo "[4/4] Grafana 응답 확인..."
HEALTH_URL="http://127.0.0.1:${GRAFANA_PORT}/api/health"
DEADLINE=$((SECONDS + 20))
READY=false
while (( SECONDS < DEADLINE )); do
    if HTTP_CODE="$(curl -fsS --max-time 2 -o /dev/null -w '%{http_code}' "${HEALTH_URL}" 2>/dev/null)" && [[ "${HTTP_CODE}" == "200" ]]; then
        READY=true
        break
    fi
    sleep 1
done

if [[ "${READY}" != "true" ]] || ! systemctl is-active --quiet grafana-server; then
    echo "[오류] grafana-server 기동 확인에 실패했습니다. journalctl -u grafana-server를 확인하세요."
    exit 1
fi

echo ""
echo "Grafana 설정 완료!"
echo "  - 상태           : $(systemctl is-active grafana-server)"
echo "  - Grafana URL    : http://${VM_IP:-127.0.0.1}:${GRAFANA_PORT}"
echo "  - Prometheus URL : ${PROMETHEUS_URL}"
