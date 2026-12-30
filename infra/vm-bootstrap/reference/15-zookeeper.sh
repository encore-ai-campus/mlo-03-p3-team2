#!/usr/bin/env bash
# 역할: Apache ZooKeeper 3.9.7 설치 (기본: master-01 단독 실행)
# 사용법:
#   sudo bash 15-zookeeper.sh
#
# 주요 환경변수:
#   ZK_USER        : 실행 계정 (기본: hadoop 계정이 있으면 hadoop, 없으면 zookeeper)
#   ZK_CLIENT_PORT : 클라이언트 포트 (기본: 2181)
#   ZK_HEAP_MB     : JVM 힙 메모리 (기본: 192MB)
#   ZK_MYID        : 서버 번호 (ZK_SERVERS 설정 시 필수)
#   ZK_SERVERS     : 앙상블 구성 (예: 1=master-01:2888:3888,2=master-02:2888:3888,3=master-03:2888:3888)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

JAVA_HOME_DIR="/usr/lib/jvm/java-17-openjdk-amd64"
ZK_VERSION="${ZK_VERSION:-3.9.7}"
ZK_DIR="/opt/apache-zookeeper-${ZK_VERSION}-bin"
ZOOKEEPER_HOME="/opt/zookeeper"
ZK_CLIENT_PORT="${ZK_CLIENT_PORT:-2181}"
ZK_HEAP_MB="${ZK_HEAP_MB:-192}"
ZK_DATA_DIR="${ZK_DATA_DIR:-/data/zookeeper}"
ZK_LOG_DIR="${ZK_LOG_DIR:-/var/log/zookeeper}"

ZK_MIRROR_URL="${ZK_TGZ_URL:-https://mirror.navercorp.com/apache/zookeeper/zookeeper-${ZK_VERSION}/apache-zookeeper-${ZK_VERSION}-bin.tar.gz}"
ZK_OFFICIAL_URL="https://downloads.apache.org/zookeeper/zookeeper-${ZK_VERSION}/apache-zookeeper-${ZK_VERSION}-bin.tar.gz"
ZK_ARCHIVE_URL="https://archive.apache.org/dist/zookeeper/zookeeper-${ZK_VERSION}/apache-zookeeper-${ZK_VERSION}-bin.tar.gz"

if id -u hadoop >/dev/null 2>&1; then
    ZK_USER="${ZK_USER:-hadoop}"
else
    ZK_USER="${ZK_USER:-zookeeper}"
fi

# 1. 필수 패키지 및 실행 계정 확인
echo "[1/5] 필수 패키지 및 실행 계정 확인..."
NEED_PKGS=()
for PKG in openjdk-17-jdk-headless wget netcat-openbsd; do
    if ! dpkg-query -W -f='${Status}' "${PKG}" 2>/dev/null | grep -q '^install ok installed$'; then
        NEED_PKGS+=("${PKG}")
    fi
done
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi
if ! id -u "${ZK_USER}" >/dev/null 2>&1; then
    useradd --system --user-group --no-create-home --shell /usr/sbin/nologin "${ZK_USER}"
fi

# 2. ZooKeeper 다운로드 및 설치 (/opt/zookeeper)
echo "[2/5] Apache ZooKeeper ${ZK_VERSION} 설치 확인..."
if [[ ! -x "${ZK_DIR}/bin/zkServer.sh" ]]; then
    TMP_DIR="$(mktemp -d)"
    trap 'rm -rf -- "${TMP_DIR}"' EXIT
    if ! wget --timeout=15 --tries=2 -qO "${TMP_DIR}/zookeeper.tgz" "${ZK_MIRROR_URL}"; then
        echo "  - Naver 미러 실패 — Apache 공식 서버에서 다운로드합니다..."
        if ! wget --timeout=15 --tries=2 -qO "${TMP_DIR}/zookeeper.tgz" "${ZK_OFFICIAL_URL}"; then
            echo "  - 공식 서버 실패 — Apache 보관 서버에서 다운로드합니다..."
            wget --timeout=30 --tries=2 -qO "${TMP_DIR}/zookeeper.tgz" "${ZK_ARCHIVE_URL}"
        fi
    fi
    tar -xzf "${TMP_DIR}/zookeeper.tgz" -C /opt
    [[ -x "${ZK_DIR}/bin/zkServer.sh" ]]
fi
ln -sfn "${ZK_DIR}" "${ZOOKEEPER_HOME}"
chown -R "${ZK_USER}:${ZK_USER}" "${ZK_DIR}"
chown -h "${ZK_USER}:${ZK_USER}" "${ZOOKEEPER_HOME}"
install -d -o "${ZK_USER}" -g "${ZK_USER}" "${ZK_DATA_DIR}" "${ZK_LOG_DIR}"

# 3. 환경변수 설정
echo "[3/5] 환경변수 설정 (/etc/profile.d/zookeeper.sh)..."
cat <<EOF > /etc/profile.d/zookeeper.sh
export ZOOKEEPER_HOME=${ZOOKEEPER_HOME}
export PATH=\$PATH:\$ZOOKEEPER_HOME/bin
EOF
chmod 0644 /etc/profile.d/zookeeper.sh

ZK_MYID="${ZK_MYID:-}"
ZK_SERVERS="${ZK_SERVERS:-}"

ZK_MODE="standalone"
if [[ -n "${ZK_SERVERS}" ]]; then
    if [[ -z "${ZK_MYID}" ]]; then
        echo "[오류] ZK_SERVERS 설정 시 이 서버의 ZK_MYID를 지정해 주세요."
        exit 1
    fi
    ZK_MODE="ensemble"
fi

# 00-common.sh 재실행으로 127.0.1.1 <hostname>이 복원된 경우 루프백 바인딩 충돌 방지
CUR_HOST="$(hostname -s)"
if grep -Eq "^127\.0\.1\.1[[:space:]]+${CUR_HOST}([[:space:]]|$)" /etc/hosts; then
    sed -i -E "s#^127\.0\.1\.1[[:space:]]+${CUR_HOST}([[:space:]]|\$).*#127.0.1.1\tlocalhost#" /etc/hosts
fi

echo "============================================================"
echo "  [역할: zookeeper] Apache ZooKeeper ${ZK_VERSION}"
echo "  USER=${ZK_USER} | PORT=${ZK_CLIENT_PORT} | MODE=${ZK_MODE}"
echo "============================================================"

# 4. zoo.cfg 작성 및 앙상블 설정
echo "[4/5] zoo.cfg 작성..."
ZK_CONF="${ZOOKEEPER_HOME}/conf/zoo.cfg"
cat <<EOF > "${ZK_CONF}"
tickTime=2000
initLimit=10
syncLimit=5
dataDir=${ZK_DATA_DIR}
clientPort=${ZK_CLIENT_PORT}
4lw.commands.whitelist=srvr,ruok
admin.enableServer=false
EOF
if [[ -n "${ZK_SERVERS}" ]]; then
    IFS=',' read -ra SERVERS <<< "${ZK_SERVERS}"
    printf 'server.%s\n' "${SERVERS[@]}" >> "${ZK_CONF}"
fi
chown "${ZK_USER}:${ZK_USER}" "${ZK_CONF}"
if [[ -n "${ZK_MYID}" ]]; then
    echo "${ZK_MYID}" > "${ZK_DATA_DIR}/myid"
    chown "${ZK_USER}:${ZK_USER}" "${ZK_DATA_DIR}/myid"
fi

# 5. systemd 서비스 등록 및 기동 확인
echo "[5/5] zookeeper.service(:${ZK_CLIENT_PORT}) 등록 및 기동 확인..."
cat <<EOF > /etc/systemd/system/zookeeper.service
[Unit]
Description=Apache ZooKeeper
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${ZK_USER}
Group=${ZK_USER}
Environment=JAVA_HOME=${JAVA_HOME_DIR}
Environment=ZOO_LOG_DIR=${ZK_LOG_DIR}
Environment=ZK_SERVER_HEAP=${ZK_HEAP_MB}
ExecStart=${ZOOKEEPER_HOME}/bin/zkServer.sh start-foreground
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable zookeeper
systemctl restart zookeeper

READY=false
for (( i=0; i<30; i++ )); do
    if systemctl is-active --quiet zookeeper && ss -ltn | grep -q ":${ZK_CLIENT_PORT} "; then
        READY=true
        break
    fi
    sleep 1
done
if [[ "${READY}" != "true" ]]; then
    echo "[오류] ZooKeeper(:${ZK_CLIENT_PORT})가 기동되지 않았습니다. journalctl -u zookeeper를 확인하세요."
    exit 1
fi
if [[ "$(echo ruok | nc -w 2 127.0.0.1 "${ZK_CLIENT_PORT}")" != "imok" ]]; then
    echo "[오류] ZooKeeper가 ruok 요청에 imok로 응답하지 않았습니다. journalctl -u zookeeper를 확인하세요."
    exit 1
fi
SRVR_MODE="$(echo srvr | nc -w 2 127.0.0.1 "${ZK_CLIENT_PORT}" | grep '^Mode:' || true)"

echo ""
echo "Apache ZooKeeper 설치 완료!"
echo "  - 상태   : $(systemctl is-active zookeeper) (ruok: imok)"
echo "  - 포트   : ${ZK_CLIENT_PORT}"
echo "  - 모드   : ${ZK_MODE}"
echo "  - srvr   : ${SRVR_MODE:-모드 확인 불가}"
