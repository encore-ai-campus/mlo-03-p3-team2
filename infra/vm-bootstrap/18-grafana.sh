#!/usr/bin/env bash
# 역할: Grafana OSS 설치 및 포트 · Prometheus 데이터소스 · 4계층 대시보드 프로비저닝
# 사용법:
#   sudo bash 18-grafana.sh
#
# 주요 환경변수:
#   GRAFANA_PORT       : Grafana HTTP 포트 (기본: 3000)
#   PROMETHEUS_URL     : Prometheus 주소 (기본: http://127.0.0.1:9090)
#   PROMETHEUS_DS_UID  : Grafana Prometheus 데이터소스 UID (기본: bg7hzghzaibcwd)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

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

echo "============================================================"
echo "  [역할: grafana] Grafana OSS 설치 및 대시보드 프로비저닝"
echo "============================================================"

# 1. 필수 패키지 확인 및 설치
echo "[1/6] 필수 패키지 확인 및 설치..."
NEED_PKGS=()
for PKG in curl wget apt-transport-https software-properties-common gpg; do
    if ! dpkg-query -W -f='${Status}' "${PKG}" 2>/dev/null | grep -q '^install ok installed$'; then
        NEED_PKGS+=("${PKG}")
    fi
done
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi

# 2. Grafana OSS 저장소 등록 및 설치
echo "[2/6] Grafana OSS 저장소 등록 및 설치..."
if [[ ! -s /usr/share/keyrings/grafana.key ]]; then
    wget -q -O - https://packages.grafana.com/gpg.key | gpg --dearmor --batch --yes -o /usr/share/keyrings/grafana.key
    chmod 0644 /usr/share/keyrings/grafana.key
fi
if [[ ! -s /etc/apt/sources.list.d/grafana.list ]]; then
    echo "deb [signed-by=/usr/share/keyrings/grafana.key] https://packages.grafana.com/oss/deb stable main" > /etc/apt/sources.list.d/grafana.list
fi
apt-get -o DPkg::Lock::Timeout=120 update
apt-get -o DPkg::Lock::Timeout=120 install -y grafana

# 3. Grafana 포트 설정
echo "[3/6] Grafana 포트 설정 (:${GRAFANA_PORT})..."
mkdir -p /etc/systemd/system/grafana-server.service.d
cat <<EOF > /etc/systemd/system/grafana-server.service.d/port.conf
[Service]
Environment="GF_SERVER_HTTP_PORT=${GRAFANA_PORT}"
EOF

# 4. Prometheus 데이터소스 및 대시보드 프로비저닝
echo "[4/6] Prometheus 데이터소스 및 대시보드 프로비저닝..."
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
                 /tmp/vm-bootstrap/04-host-deep-dive-use.json \
                 /tmp/vm-bootstrap/05-cluster-overview-all-hosts.json; do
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

if [[ -f /tmp/vm-bootstrap/enshora-down-alerts.yml ]]; then
    install -d -o grafana -g grafana -m 0755 /etc/grafana/provisioning/alerting
    ALERT_FILE=/etc/grafana/provisioning/alerting/enshora-down-alerts.yml
    ESCAPED_UID=$(printf '%s' "${PROMETHEUS_DS_UID}" | sed 's/[\\&|]/\\&/g')
    sed "s|bg7hzghzaibcwd|${ESCAPED_UID}|g" /tmp/vm-bootstrap/enshora-down-alerts.yml > "${ALERT_FILE}"
    chown grafana:grafana "${ALERT_FILE}"
    chmod 0644 "${ALERT_FILE}"
    echo "  - 프로비저닝된 알림 규칙: ${ALERT_FILE}"
fi

# 5. systemd 서비스 기동 및 방화벽 설정
echo "[5/6] grafana-server.service 기동 및 방화벽 설정..."
systemctl daemon-reload
systemctl enable grafana-server
systemctl restart grafana-server

if command -v ufw >/dev/null && LC_ALL=C ufw status | grep -q '^Status: active$'; then
    ufw allow "${GRAFANA_PORT}/tcp"
fi

# 6. 서비스 응답 확인
echo "[6/6] Grafana 응답 확인..."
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
