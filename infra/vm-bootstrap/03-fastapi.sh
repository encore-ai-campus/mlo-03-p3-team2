#!/usr/bin/env bash
# 역할: FastAPI (Python 3.14) 설치 및 설정
# 참고: 수업 배포 가이드(deadsnakes PPA) 및 infra/jenkins/backend/Jenkinsfile
# 선택 환경변수:
#   APP_ROOT     (기본: /srv/fastapi)
#   APP_PORT     (기본: 8000)
#   APP_MODULE   (기본: user.main:app)
#   SERVICE_NAME (기본: enshora-backend.service)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: fastapi] FastAPI (Python 3.14) 설치"
echo "============================================================"

# 1. Python 3.14 설치 (deadsnakes PPA)
echo "[1/1] Python 3.14 설치..."
apt-get update
apt-get install -y software-properties-common curl rsync
add-apt-repository -y ppa:deadsnakes/ppa
apt-get update
apt-get install -y python3.14 python3.14-venv python3.14-dev

FASTAPI_MODE="${FASTAPI_MODE:-multi}"
if [ "${FASTAPI_MODE}" = multi ]; then
    id -u enshora-admin >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin enshora-admin
    mkdir -p /srv/fastapi/releases /srv/fastapi-video/releases
    install -d -o enshora-admin -g enshora-admin /srv/fastapi-admin /srv/fastapi-admin/releases

    # current 링크는 Jenkins가 배포 시 생성합니다.
    write_unit() {
        local name="$1" root="$2" args="$3" options=""
        local network="After=network.target" restart=on-failure
        if [ "$name" = enshora-video-broadcast-sync ]; then
            network="After=network-online.target
Wants=network-online.target"
            restart=always
        elif [ "$root" = /srv/fastapi-admin ]; then
            options="User=enshora-admin
Group=enshora-admin
NoNewPrivileges=true
UMask=0077"
        fi
        cat > "/etc/systemd/system/${name}.service" <<EOF
[Unit]
Description=Enshora ${name}
${network}
ConditionFileIsExecutable=${root}/current/.venv/bin/python

[Service]
${options}
WorkingDirectory=${root}/current
ExecStart=${root}/current/.venv/bin/python ${args}
Restart=${restart}
RestartSec=5
TimeoutStopSec=20

[Install]
WantedBy=multi-user.target
EOF
    }

    write_unit enshora-backend /srv/fastapi "-m uvicorn user.main:app --host 0.0.0.0 --port 8000"
    write_unit enshora-admin /srv/fastapi-admin "-B -m uvicorn admin.main:app --host 0.0.0.0 --port 8100"
    write_unit enshora-admin-lists /srv/fastapi-admin "-B -m admin.realtime.worker --lists"
    write_unit enshora-admin-realtime /srv/fastapi-admin "-B -m admin.realtime.worker"
    write_unit enshora-video /srv/fastapi-video "-m uvicorn video.main:app --host 0.0.0.0 --port 8200"
    write_unit enshora-video-broadcast-sync /srv/fastapi-video "-m video.sync.broadcast_catalog"

    systemctl daemon-reload
    systemctl enable enshora-backend.service enshora-admin.service enshora-admin-lists.service \
        enshora-admin-realtime.service enshora-video.service enshora-video-broadcast-sync.service
    exit 0
elif [ "${FASTAPI_MODE}" != single ]; then
    echo "[오류] FASTAPI_MODE는 multi 또는 single이어야 합니다."
    exit 1
fi

APP_ROOT="${APP_ROOT:-/srv/fastapi}"
APP_PORT="${APP_PORT:-8000}"
APP_MODULE="${APP_MODULE:-user.main:app}"
SERVICE_NAME="${SERVICE_NAME:-enshora-backend.service}"

echo "============================================================"
echo "  [역할: fastapi] FastAPI (Python 3.14) 설정 - ${SERVICE_NAME} (:${APP_PORT})"
echo "============================================================"

# 1. 배포 디렉터리 생성
echo "[1/2] ${APP_ROOT}/releases 디렉터리 생성..."
mkdir -p "${APP_ROOT}/releases"
chmod 755 "${APP_ROOT}" "${APP_ROOT}/releases"

# 2. systemd 서비스 등록 (Jenkins 배포에서 systemctl restart로 사용)
echo "[2/2] /etc/systemd/system/${SERVICE_NAME} 등록..."
cat <<EOF > "/etc/systemd/system/${SERVICE_NAME}"
[Unit]
Description=Enshora backend (${APP_PORT})
After=network.target

[Service]
Type=simple
WorkingDirectory=${APP_ROOT}/current
ExecStart=${APP_ROOT}/current/.venv/bin/python -m uvicorn ${APP_MODULE} --host 0.0.0.0 --port ${APP_PORT}
Restart=on-failure
TimeoutStopSec=20

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl try-restart "${SERVICE_NAME}"

echo ""
echo "v2 단일 FastAPI 환경 설정 완료!"
echo "  - Python : $(python3.14 --version)"
echo "  - 서비스 : ${SERVICE_NAME} (${APP_MODULE}, 포트 ${APP_PORT})"
echo "  - 안내 : Jenkins 배포를 실행하면 ${APP_ROOT}/current가 생성되고 서비스가 자동 시작됩니다."
