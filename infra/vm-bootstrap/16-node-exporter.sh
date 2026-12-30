#!/usr/bin/env bash
# 역할: Prometheus Node Exporter 설치 및 설정 및 기동
# 사용법:
#   sudo bash 16-node-exporter.sh
#
# 주요 환경변수:
#   NODE_EXPORTER_PORT        : 메트릭 포트 (기본: 9100)
#   NODE_EXPORTER_LISTEN_ADDR : 수신 주소 (기본: :포트)
#   PROMETHEUS_SERVER_IP      : 접근 허용 IP (기본: 192.168.0.251, 빈 값: 전체 허용)
#   NODE_EXPORTER_EXTRA_ARGS  : 추가 실행 옵션

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

# 1. 필수 패키지 확인 및 설치
echo "[1/4] 필수 패키지 확인 및 설치..."
NEED_PKGS=()
for PKG in prometheus-node-exporter curl; do
    if ! dpkg-query -W -f='${Status}' "${PKG}" 2>/dev/null | grep -q '^install ok installed$'; then
        NEED_PKGS+=("${PKG}")
    fi
done
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi

NODE_EXPORTER_PORT="${NODE_EXPORTER_PORT:-9100}"
NODE_EXPORTER_LISTEN_ADDR="${NODE_EXPORTER_LISTEN_ADDR:-:${NODE_EXPORTER_PORT}}"
PROMETHEUS_SERVER_IP="${PROMETHEUS_SERVER_IP-192.168.0.251}"
NODE_EXPORTER_EXTRA_ARGS="${NODE_EXPORTER_EXTRA_ARGS:-}"

# IPv6 주소에 포함된 콜론을 유지하도록 마지막 콜론에서 나눕니다.
LISTEN_HOST="${NODE_EXPORTER_LISTEN_ADDR%:*}"
LISTEN_PORT="${NODE_EXPORTER_LISTEN_ADDR##*:}"
if [[ "${NODE_EXPORTER_LISTEN_ADDR}" != *:* || ! "${LISTEN_PORT}" =~ ^[0-9]{1,5}$ ]] ||
    (( 10#${LISTEN_PORT} < 1 || 10#${LISTEN_PORT} > 65535 )); then
    echo "[오류] NODE_EXPORTER_LISTEN_ADDR의 포트는 1~65535 사이의 숫자로 지정해 주세요."
    exit 1
fi

case "${LISTEN_HOST}" in
    ""|0.0.0.0|::) HEALTH_HOST="127.0.0.1" ;;
    "[::]") HEALTH_HOST="[::1]" ;;
    *) HEALTH_HOST="${LISTEN_HOST}" ;;
esac

if ! dpkg-query -W -f='${Status}' prometheus-node-exporter 2>/dev/null | grep -q '^install ok installed$' ||
    ! command -v prometheus-node-exporter >/dev/null || ! command -v curl >/dev/null; then
    echo "[오류] prometheus-node-exporter 또는 curl이 없습니다. 16-node-exporter.sh의 패키지 설치 단계를 확인해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: node-exporter] Prometheus Node Exporter"
echo "============================================================"

# 2. 실행 옵션 설정
echo "[2/4] /etc/default/prometheus-node-exporter 작성..."
cat <<EOF > /etc/default/prometheus-node-exporter
ARGS="--web.listen-address=${NODE_EXPORTER_LISTEN_ADDR}${NODE_EXPORTER_EXTRA_ARGS:+ ${NODE_EXPORTER_EXTRA_ARGS}}"
EOF
chmod 0644 /etc/default/prometheus-node-exporter

# 3. systemd 서비스 기동 및 방화벽 설정
echo "[3/4] prometheus-node-exporter.service 기동 및 방화벽 설정..."
systemctl daemon-reload
systemctl enable prometheus-node-exporter
systemctl restart prometheus-node-exporter

if command -v ufw >/dev/null && LC_ALL=C ufw status | grep -q '^Status: active$'; then
    if [[ -n "${PROMETHEUS_SERVER_IP}" ]]; then
        ufw --force delete allow "${LISTEN_PORT}/tcp" >/dev/null 2>&1 || true
        ufw allow from "${PROMETHEUS_SERVER_IP}" to any port "${LISTEN_PORT}" proto tcp
    else
        ufw allow "${LISTEN_PORT}/tcp"
    fi
fi

# 4. 메트릭 응답 확인
echo "[4/4] 메트릭 응답 확인..."
METRICS_URL="http://${HEALTH_HOST}:${LISTEN_PORT}/metrics"
READY=false
DEADLINE=$((SECONDS + 10))
while (( SECONDS < DEADLINE )); do
    if HTTP_CODE="$(curl -fsS --max-time 1 -o /dev/null -w '%{http_code}' "${METRICS_URL}" 2>/dev/null)" && [[ "${HTTP_CODE}" == "200" ]]; then
        READY=true
        break
    fi
    if (( SECONDS < DEADLINE )); then
        sleep 1
    fi
done
if [[ "${READY}" != "true" ]] || ! systemctl is-active --quiet prometheus-node-exporter; then
    echo "[오류] Node Exporter 기동 확인에 실패했습니다. journalctl -u prometheus-node-exporter를 확인하세요."
    exit 1
fi

echo ""
echo "Prometheus Node Exporter 설정 완료!"
echo "  - 상태      : $(systemctl is-active prometheus-node-exporter)"
echo "  - 수신 주소 : ${NODE_EXPORTER_LISTEN_ADDR}"
echo "  - 버전      : $(prometheus-node-exporter --version 2>&1 | sed -n '1p')"
echo "  - 메트릭 URL: ${METRICS_URL}"
