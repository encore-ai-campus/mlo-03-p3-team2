#!/usr/bin/env bash
# 역할: MongoDB 8.0 설치 및 설정
# 참고: 수업 문서 서비스 프로젝트 배포.txt (Ubuntu 24.04 noble 기준)
# 선택 환경변수:
#   MONGO_USER     (예: admin 또는 team)
#   MONGO_PASSWORD (관리자 비밀번호 — 미지정 시 계정 생성은 건너뜀)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: mongo] MongoDB 8.0 설치"
echo "============================================================"

# 1. MongoDB 8.0 APT 저장소 추가 및 설치
echo "[1/1] mongodb-org 8.0 설치..."
apt-get update
apt-get install -y curl gnupg
curl -fsSL https://www.mongodb.org/static/pgp/server-8.0.asc \
    | gpg --dearmor --yes -o /usr/share/keyrings/mongodb-server-8.0.gpg
echo "deb [ arch=amd64,arm64 signed-by=/usr/share/keyrings/mongodb-server-8.0.gpg ] https://repo.mongodb.org/apt/ubuntu noble/mongodb-org/8.0 multiverse" \
    > /etc/apt/sources.list.d/mongodb-org-8.0.list
apt-get update
apt-get install -y mongodb-org

MONGO_USER="${MONGO_USER:-}"
MONGO_PASSWORD="${MONGO_PASSWORD:-}"

echo "============================================================"
echo "  [역할: mongo] MongoDB 8.0 설정"
echo "============================================================"

systemctl enable --now mongod

# mongod가 27017 포트에서 응답할 때까지 최대 20회(약 20초) 대기
MONGO_READY=0
for _ in $(seq 1 20); do
    if mongosh --quiet --eval "db.runCommand({ ping: 1 })" >/dev/null 2>&1; then
        MONGO_READY=1
        break
    fi
    sleep 1
done
if [ "${MONGO_READY}" -ne 1 ]; then
    echo "[오류] mongod가 27017 포트에서 응답하지 않습니다."
    exit 1
fi

# 1. 관리자 계정 생성 및 원격 접속/인증 활성화 (계정·비밀번호 모두 지정 시에만 외부 개방)
if [ -n "${MONGO_USER}" ] && [ -n "${MONGO_PASSWORD}" ]; then
    echo "[1/2] MongoDB admin 계정 '${MONGO_USER}' 확인/생성..."
    export MONGO_USER MONGO_PASSWORD
    if mongosh --quiet -u "${MONGO_USER}" -p "${MONGO_PASSWORD}" --authenticationDatabase admin --eval "db.runCommand({ ping: 1 })" >/dev/null 2>&1; then
        echo "  - 기존 계정 '${MONGO_USER}' 인증 확인 완료 (생성 생략)"
    else
        mongosh --quiet admin --eval '
            const u = process.env.MONGO_USER;
            const p = process.env.MONGO_PASSWORD;
            if (!db.getUser(u)) {
                db.createUser({ user: u, pwd: p, roles: [ { role: "root", db: "admin" } ] });
            }
        '
    fi

    echo "[2/2] /etc/mongod.conf 원격 접속(0.0.0.0) 및 인증(authorization: enabled) 설정..."
    sed -i -E 's|^([[:space:]]*bindIp:).*|\1 0.0.0.0|' /etc/mongod.conf
    # 기존 인증 설정을 교체해 반복 실행 시 키 중복 방지
    sed -i -E '/^#?security:/,/^[^[:space:]#]/ { /^[[:space:]]+authorization:/d; }' /etc/mongod.conf
    if grep -qE '^#?security:' /etc/mongod.conf; then
        sed -i -E 's|^#?security:.*|security:\n  authorization: enabled|' /etc/mongod.conf
    else
        printf '\nsecurity:\n  authorization: enabled\n' >> /etc/mongod.conf
    fi
    systemctl restart mongod
else
    echo "[1/2] MONGO_USER / MONGO_PASSWORD 미지정 — 계정 생성을 건너뜁니다."
    echo "[2/2] 무인증 외부 노출 방지를 위해 bindIp는 127.0.0.1로 유지합니다."
fi

INSTALL_EXPORTER="${INSTALL_EXPORTER:-true}"
MONGODB_EXPORTER_VERSION="${MONGODB_EXPORTER_VERSION:-0.41.2}"
if [ "$INSTALL_EXPORTER" = true ]; then
    (
        tmp="$(mktemp -d)"
        trap 'rm -rf "$tmp"' EXIT
        archive="mongodb_exporter-${MONGODB_EXPORTER_VERSION}.linux-amd64"
        curl -fsSL --retry 3 "https://github.com/percona/mongodb_exporter/releases/download/v${MONGODB_EXPORTER_VERSION}/${archive}.tar.gz" \
            | tar -xz -C "$tmp" "${archive}/mongodb_exporter"
        install -m 755 "$tmp/${archive}/mongodb_exporter" /usr/local/bin/mongodb_exporter
    )

    install -m 600 /dev/null /etc/default/mongodb-exporter
    if [ -n "${MONGO_USER}" ] && [ -n "${MONGO_PASSWORD}" ]; then
        python3 - <<'PY' > /etc/default/mongodb-exporter
import os
from urllib.parse import quote

user = quote(os.environ["MONGO_USER"], safe="")
password = quote(os.environ["MONGO_PASSWORD"], safe="")
print(f"MONGODB_URI=mongodb://{user}:{password}@127.0.0.1:27017/admin")
PY
    else
        echo "MONGODB_URI=mongodb://127.0.0.1:27017" > /etc/default/mongodb-exporter
    fi
    cat > /etc/systemd/system/mongodb-exporter.service <<'EOF'
[Unit]
Description=Prometheus mongodb exporter
After=network.target mongod.service

[Service]
EnvironmentFile=/etc/default/mongodb-exporter
ExecStart=/usr/local/bin/mongodb_exporter --compatible-mode --web.listen-address=:9216
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    systemctl enable mongodb-exporter.service
    systemctl restart mongodb-exporter.service
    systemctl is-active --quiet mongodb-exporter.service
fi

echo "MongoDB 설정 완료: $(systemctl is-active mongod) (포트 27017)"
