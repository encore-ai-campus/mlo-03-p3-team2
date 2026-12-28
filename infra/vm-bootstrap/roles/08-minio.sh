#!/usr/bin/env bash
# 역할: MinIO 분산 오브젝트 스토리지 설치 및 데이터 디스크 마운트/클러스터 설정
# 필수 환경변수 (기존 /etc/default/minio 가 없을 때):
#   MINIO_ROOT_USER     (예: admin)
#   MINIO_ROOT_PASSWORD (관리자 비밀번호, 8자 이상 권장)
# 선택 환경변수:
#   MINIO_VOLUMES       (기본: ${MINIO_MOUNT_DIR} 단일 노드, 2노드 분산 예시: http://192.168.0.18{1...2}:9000/mnt/data-01)
#   MINIO_OPTS          (기본: --address :9000 --console-address :9001)
#   MINIO_DISK          (기본: /dev/sdb)
#   MINIO_MOUNT_DIR     (기본: /mnt/data-01)
#   MINIO_FS_TYPE       (기본: ext4)
#   MINIO_VERSION       (기본: latest)
#   MINIO_REINSTALL     (기본: false, true 지정 시 /usr/local/bin/minio 재빌드)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

MINIO_ROOT_USER="${MINIO_ROOT_USER:-}"
MINIO_ROOT_PASSWORD="${MINIO_ROOT_PASSWORD:-}"
MINIO_DISK="${MINIO_DISK:-/dev/sdb}"
MINIO_MOUNT_DIR="${MINIO_MOUNT_DIR:-/mnt/data-01}"
MINIO_FS_TYPE="${MINIO_FS_TYPE:-ext4}"
MINIO_VOLUMES="${MINIO_VOLUMES:-${MINIO_MOUNT_DIR}}"
MINIO_OPTS="${MINIO_OPTS:---address :9000 --console-address :9001}"
MINIO_VERSION="${MINIO_VERSION:-latest}"
MINIO_REINSTALL="${MINIO_REINSTALL:-false}"

if [ ! -f /etc/default/minio ] && { [ -z "${MINIO_ROOT_USER}" ] || [ -z "${MINIO_ROOT_PASSWORD}" ]; }; then
    echo "[오류] MINIO_ROOT_USER와 MINIO_ROOT_PASSWORD를 지정해 주세요."
    exit 1
fi

case "${MINIO_DISK}" in
    *nvme*|*mmcblk*|*loop*) MINIO_PART="${MINIO_DISK}p1" ;;
    *)                      MINIO_PART="${MINIO_DISK}1" ;;
esac

echo "============================================================"
echo "  [역할: minio] MinIO 오브젝트 스토리지 설치"
echo "  DISK=${MINIO_DISK} -> ${MINIO_MOUNT_DIR} | VOLUMES=${MINIO_VOLUMES}"
echo "============================================================"

# 1. Go 설치 및 MinIO 바이너리 빌드/설치
echo "[1/5] golang-go 및 MinIO(${MINIO_VERSION}) 바이너리 설치 확인..."
if [ ! -x /usr/local/bin/minio ] || [ "${MINIO_REINSTALL}" = "true" ]; then
    apt-get update
    apt-get install -y golang-go
    go install -v "github.com/minio/minio@${MINIO_VERSION}"
    install -m 755 "$(go env GOPATH)/bin/minio" /usr/local/bin/minio
else
    echo "  - 기존 /usr/local/bin/minio 바이너리 확인 완료 (재설치 생략)"
fi

# 2. 저장소용 추가 디스크 인식 (필요 시 SCSI 버스 재스캔)
echo "[2/5] 저장소 디스크(${MINIO_DISK}) 인식 확인..."
if [ ! -b "${MINIO_DISK}" ]; then
    echo "  - ${MINIO_DISK} 미인식 — SCSI 버스 재스캔을 시도합니다..."
    if command -v rescan-scsi-bus.sh >/dev/null 2>&1; then
        rescan-scsi-bus.sh >/dev/null 2>&1 || true
    fi
    for HOST_SCAN in /sys/class/scsi_host/host*/scan; do
        [ -w "${HOST_SCAN}" ] && echo "- - -" > "${HOST_SCAN}" || true
    done
    udevadm settle || true
    sleep 2
fi

if [ ! -b "${MINIO_DISK}" ]; then
    echo "[오류] 데이터 디스크(${MINIO_DISK})를 찾을 수 없습니다."
    echo "       VMware에서 저장소용 HDD를 추가했는지 확인하거나 MINIO_DISK 환경변수를 지정하세요."
    exit 1
fi

# 3. 파티션 · 파일시스템 생성 및 마운트 (/etc/fstab 영구 등록)
echo "[3/5] 파티션(${MINIO_PART}) · 파일시스템 · 마운트(${MINIO_MOUNT_DIR}) 설정..."
if [ ! -b "${MINIO_PART}" ]; then
    RAW_FS="$(blkid -o value -s TYPE "${MINIO_DISK}" 2>/dev/null || true)"
    if [ -n "${RAW_FS}" ]; then
        echo "[오류] ${MINIO_DISK}에 이미 파티션 없는 파일시스템(${RAW_FS})이 존재합니다. 데이터 보호를 위해 중단합니다."
        exit 1
    fi
    printf 'label: dos\n, , 83\n' | sfdisk "${MINIO_DISK}"
    partprobe "${MINIO_DISK}" >/dev/null 2>&1 || true
    udevadm settle || true
    for _ in $(seq 1 5); do
        [ -b "${MINIO_PART}" ] && break
        sleep 1
    done
fi

if [ ! -b "${MINIO_PART}" ]; then
    echo "[오류] 파티션 장치(${MINIO_PART})가 생성되지 않았습니다."
    exit 1
fi

EXISTING_FS="$(blkid -o value -s TYPE "${MINIO_PART}" 2>/dev/null || true)"
if [ -z "${EXISTING_FS}" ]; then
    echo "  - ${MINIO_PART}에 ${MINIO_FS_TYPE} 파일시스템 생성 중..."
    mkfs -t "${MINIO_FS_TYPE}" "${MINIO_PART}"
    MOUNT_FS_TYPE="${MINIO_FS_TYPE}"
else
    echo "  - 기존 파일시스템(${EXISTING_FS})을 유지합니다 (포맷 생략)."
    MOUNT_FS_TYPE="${EXISTING_FS}"
fi

mkdir -p "${MINIO_MOUNT_DIR}"
PART_UUID="$(blkid -o value -s UUID "${MINIO_PART}")"
if [ -z "${PART_UUID}" ]; then
    echo "[오류] ${MINIO_PART}의 UUID를 확인할 수 없습니다."
    exit 1
fi

FSTAB_LINE="UUID=${PART_UUID} ${MINIO_MOUNT_DIR} ${MOUNT_FS_TYPE} defaults,nofail 0 2"
awk -v mp="${MINIO_MOUNT_DIR}" '$2 != mp' /etc/fstab > /etc/fstab.tmp && mv /etc/fstab.tmp /etc/fstab
echo "${FSTAB_LINE}" >> /etc/fstab
systemctl daemon-reload

if ! mountpoint -q "${MINIO_MOUNT_DIR}"; then
    mount "${MINIO_MOUNT_DIR}"
fi
df -h "${MINIO_MOUNT_DIR}"

# 4. 클러스터 환경 설정 (/etc/default/minio)
echo "[4/5] /etc/default/minio 설정 반영..."
if [ -n "${MINIO_ROOT_USER}" ] && [ -n "${MINIO_ROOT_PASSWORD}" ]; then
    ESC_USER="${MINIO_ROOT_USER//\\/\\\\}"
    ESC_USER="${ESC_USER//\"/\\\"}"
    ESC_PASS="${MINIO_ROOT_PASSWORD//\\/\\\\}"
    ESC_PASS="${ESC_PASS//\"/\\\"}"
    ESC_VOLUMES="${MINIO_VOLUMES//\\/\\\\}"
    ESC_VOLUMES="${ESC_VOLUMES//\"/\\\"}"
    ESC_OPTS="${MINIO_OPTS//\\/\\\\}"
    ESC_OPTS="${ESC_OPTS//\"/\\\"}"

    umask 077
    cat <<EOF > /etc/default/minio
MINIO_ROOT_USER="${ESC_USER}"
MINIO_ROOT_PASSWORD="${ESC_PASS}"

MINIO_VOLUMES="${ESC_VOLUMES}"

MINIO_OPTS="${ESC_OPTS}"
EOF
    chmod 600 /etc/default/minio
    umask 022
else
    echo "  - MINIO_ROOT_USER / MINIO_ROOT_PASSWORD 미지정 — 기존 /etc/default/minio를 유지합니다."
fi

# 5. systemd 서비스 등록 및 시작
echo "[5/5] minio.service 등록 및 시작..."
cat <<EOF > /etc/systemd/system/minio.service
[Unit]
Description=MinIO Distributed Object Storage
Wants=network-online.target
After=network-online.target
RequiresMountsFor=${MINIO_MOUNT_DIR}

[Service]
Type=simple

User=root
Group=root

EnvironmentFile=/etc/default/minio

ExecStartPre=/usr/bin/mountpoint -q ${MINIO_MOUNT_DIR}

ExecStart=/usr/local/bin/minio server \$MINIO_OPTS \$MINIO_VOLUMES

Restart=always
RestartSec=5
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable minio
systemctl restart minio

echo ""
echo "MinIO 설치 완료!"
echo "  - minio   : $(systemctl is-active minio)"
echo "  - 마운트  : ${MINIO_MOUNT_DIR} (${MINIO_PART})"
echo "  - 볼륨    : ${MINIO_VOLUMES}"
echo "  - 포트    : API :9000 / Console :9001"
