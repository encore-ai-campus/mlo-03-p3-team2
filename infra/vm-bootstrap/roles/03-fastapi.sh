#!/usr/bin/env bash
# 역할: FastAPI 백엔드 서버 환경 설치 (Python 3.14 + systemd 서비스)
# 참고: 수업 배포 가이드(deadsnakes PPA) 및 infra/jenkins/backend/Jenkinsfile
# 선택 환경변수:
#   APP_PORT     (기본: 8000 / 관리자: 8100 / 영상: 8200 / 실시간: 8300)
#   APP_MODULE   (기본: app.main:app / 관리자: admin.main:app / 영상: video.main:app / 실시간: live.main:app)
#   SERVICE_NAME (기본: enshora-backend.service)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

APP_PORT="${APP_PORT:-8000}"
APP_MODULE="${APP_MODULE:-app.main:app}"
SERVICE_NAME="${SERVICE_NAME:-enshora-backend.service}"

echo "============================================================"
echo "  [역할: fastapi] Python 3.14 및 ${SERVICE_NAME} (:${APP_PORT}) 설치"
echo "============================================================"

# 1. Python 3.14 설치 (deadsnakes PPA)
echo "[1/3] Python 3.14 설치..."
apt-get update
apt-get install -y software-properties-common curl
add-apt-repository -y ppa:deadsnakes/ppa
apt-get update
apt-get install -y python3.14 python3.14-venv python3.14-dev

# 2. 배포 및 미디어 디렉터리 생성
echo "[2/3] /srv/fastapi 및 /srv/media/shorts/pixabay 디렉터리 생성..."
mkdir -p /srv/fastapi/releases /srv/fastapi/certs /srv/media/shorts/pixabay
chmod 755 /srv/fastapi /srv/fastapi/releases /srv/fastapi/certs /srv/media /srv/media/shorts /srv/media/shorts/pixabay

# 3. systemd 서비스 등록 (Jenkins 배포에서 systemctl restart로 사용)
echo "[3/3] /etc/systemd/system/${SERVICE_NAME} 등록..."
cat <<EOF > "/etc/systemd/system/${SERVICE_NAME}"
[Unit]
Description=Enshora backend (${APP_PORT})
After=network.target

[Service]
Type=simple
WorkingDirectory=/srv/fastapi/current
ExecStart=/srv/fastapi/current/.venv/bin/python -m uvicorn ${APP_MODULE} --host 0.0.0.0 --port ${APP_PORT}
Restart=on-failure
TimeoutStopSec=20

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"

echo ""
echo "FastAPI 기본 환경 설치 완료!"
echo "  - Python : $(python3.14 --version)"
echo "  - 서비스 : ${SERVICE_NAME} (${APP_MODULE}, 포트 ${APP_PORT})"
echo "  - 안내 1 : ES HTTPS 연동 시 es-01의 /etc/elasticsearch/certs/http_ca.crt를 /srv/fastapi/certs/http_ca.crt로 복사하세요."
echo "  - 안내 2 : Jenkins 배포를 실행하면 /srv/fastapi/current가 생성되고 서비스가 자동 시작됩니다."
