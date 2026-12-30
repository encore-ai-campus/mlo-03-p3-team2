#!/usr/bin/env bash
# 역할: Prometheus 및 Grafana 설치 및 설정 및 기동
# 사용법:
#   sudo bash 17-prometheus.sh
#
# 주요 환경변수:
#   PROMETHEUS_PORT : Prometheus 포트 (기본: 9090)
#   GRAFANA_PORT    : Grafana 포트 (기본: 3000)
#   SCRAPE_INTERVAL : 기본 설정의 메트릭 수집 주기 (기본: 5s)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

# 1. 필수 패키지 확인 및 설치
echo "[1/5] 필수 패키지 확인 및 설치..."
NEED_PKGS=()
for PKG in prometheus curl wget apt-transport-https software-properties-common gpg; do
    if ! dpkg-query -W -f='${Status}' "${PKG}" 2>/dev/null | grep -q '^install ok installed$'; then
        NEED_PKGS+=("${PKG}")
    fi
done
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi

# 2. Grafana OSS 저장소 등록 및 설치
echo "[2/5] Grafana OSS 저장소 등록 및 설치..."
if [[ ! -s /usr/share/keyrings/grafana.key ]]; then
    curl -fsSL https://packages.grafana.com/gpg.key | gpg --dearmor --batch --yes -o /usr/share/keyrings/grafana.key
    chmod 0644 /usr/share/keyrings/grafana.key
fi
if [[ ! -s /etc/apt/sources.list.d/grafana.list ]]; then
    echo "deb [signed-by=/usr/share/keyrings/grafana.key] https://apt.grafana.com stable main" > /etc/apt/sources.list.d/grafana.list
fi
apt-get -o DPkg::Lock::Timeout=120 update
apt-get -o DPkg::Lock::Timeout=120 install -y grafana

PROMETHEUS_PORT="${PROMETHEUS_PORT:-9090}"
GRAFANA_PORT="${GRAFANA_PORT:-3000}"
SCRAPE_INTERVAL="${SCRAPE_INTERVAL:-5s}"

for PORT in "${PROMETHEUS_PORT}" "${GRAFANA_PORT}"; do
    if [[ ! "${PORT}" =~ ^[0-9]{1,5}$ ]] || (( 10#${PORT} < 1 || 10#${PORT} > 65535 )); then
        echo "[오류] PROMETHEUS_PORT와 GRAFANA_PORT는 1~65535 사이의 숫자로 지정해 주세요."
        exit 1
    fi
done

if ! command -v prometheus >/dev/null || ! command -v curl >/dev/null ||
    ! systemctl cat grafana-server.service >/dev/null 2>&1; then
    echo "[오류] prometheus, grafana-server 또는 curl이 없습니다. 17-prometheus.sh의 패키지 설치 단계를 확인해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: prometheus] Prometheus 및 Grafana"
echo "============================================================"

# 3. Prometheus 수집 대상 및 Grafana 데이터 소스 설정
echo "[3/5] Prometheus 및 Grafana 설정..."
cat <<EOF > /etc/default/prometheus
ARGS="--web.listen-address=:${PROMETHEUS_PORT}"
EOF
chmod 0644 /etc/default/prometheus

if [[ -f /tmp/vm-bootstrap/prometheus.local.yml ]]; then
    install -o prometheus -g prometheus -m 0644 /tmp/vm-bootstrap/prometheus.local.yml /etc/prometheus/prometheus.yml
else
    cat <<EOF > /etc/prometheus/prometheus.yml
global:
  scrape_interval: ${SCRAPE_INTERVAL}

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["localhost:${PROMETHEUS_PORT}"]
EOF
    chown prometheus:prometheus /etc/prometheus/prometheus.yml
    chmod 0644 /etc/prometheus/prometheus.yml
fi

mkdir -p /etc/systemd/system/grafana-server.service.d
cat <<EOF > /etc/systemd/system/grafana-server.service.d/port.conf
[Service]
Environment="GF_SERVER_HTTP_PORT=${GRAFANA_PORT}"
EOF

mkdir -p /etc/grafana/provisioning/datasources
cat <<EOF > /etc/grafana/provisioning/datasources/prometheus.yml
apiVersion: 1
datasources:
  - name: Prometheus
    uid: prometheus
    type: prometheus
    access: proxy
    url: http://127.0.0.1:${PROMETHEUS_PORT}
    isDefault: true
EOF

if [[ -f /tmp/vm-bootstrap/enshora-benchmark-dashboard.json ]]; then
    install -d -o grafana -g grafana -m 0755 /var/lib/grafana/dashboards
    install -o grafana -g grafana -m 0644 /tmp/vm-bootstrap/enshora-benchmark-dashboard.json /var/lib/grafana/dashboards/enshora-benchmark.json
    mkdir -p /etc/grafana/provisioning/dashboards
    cat <<EOF > /etc/grafana/provisioning/dashboards/enshora.yml
apiVersion: 1
providers:
  - name: Enshora
    type: file
    options:
      path: /var/lib/grafana/dashboards
EOF
fi

# 4. systemd 서비스 기동 및 방화벽 설정
echo "[4/5] prometheus.service 및 grafana-server.service 기동 및 방화벽 설정..."
systemctl daemon-reload
systemctl enable prometheus grafana-server
systemctl restart prometheus grafana-server

if command -v ufw >/dev/null && LC_ALL=C ufw status | grep -q '^Status: active$'; then
    ufw allow "${PROMETHEUS_PORT}/tcp"
    ufw allow "${GRAFANA_PORT}/tcp"
fi

# 5. 서비스 응답 확인
echo "[5/5] Prometheus 및 Grafana 응답 확인..."
PROMETHEUS_URL="http://127.0.0.1:${PROMETHEUS_PORT}/-/ready"
GRAFANA_URL="http://127.0.0.1:${GRAFANA_PORT}/api/health"
DEADLINE=$((SECONDS + 15))
for SERVICE in prometheus grafana-server; do
    if [[ "${SERVICE}" == "prometheus" ]]; then
        HEALTH_URL="${PROMETHEUS_URL}"
    else
        HEALTH_URL="${GRAFANA_URL}"
    fi
    READY=false
    while (( SECONDS < DEADLINE )); do
        if HTTP_CODE="$(curl -fsS --max-time 1 -o /dev/null -w '%{http_code}' "${HEALTH_URL}" 2>/dev/null)" && [[ "${HTTP_CODE}" == "200" ]]; then
            READY=true
            break
        fi
        if (( SECONDS < DEADLINE )); then
            sleep 1
        fi
    done
    if [[ "${READY}" != "true" ]] || ! systemctl is-active --quiet "${SERVICE}"; then
        echo "[오류] ${SERVICE} 기동 확인에 실패했습니다. journalctl -u ${SERVICE}를 확인하세요."
        exit 1
    fi
done

echo ""
echo "Prometheus 및 Grafana 설정 완료!"
echo "  - Prometheus 상태 : $(systemctl is-active prometheus)"
echo "  - Prometheus URL  : ${PROMETHEUS_URL}"
echo "  - Grafana 상태    : $(systemctl is-active grafana-server)"
echo "  - Grafana URL     : ${GRAFANA_URL}"
