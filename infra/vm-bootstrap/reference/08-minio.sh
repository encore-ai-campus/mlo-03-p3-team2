#!/usr/bin/env bash
# 역할: MinIO 오브젝트 스토리지 설치 및 설정
# 필수 환경변수 (기존 /etc/default/minio 가 없을 때):
#   MINIO_ROOT_USER     (예: admin)
#   MINIO_ROOT_PASSWORD (관리자 비밀번호, 8자 이상 권장)
# 선택 환경변수:
#   MINIO_VERSION       (기본: latest)
#   MINIO_REINSTALL     (기본: false, true 지정 시 /usr/local/bin/minio 재빌드)
#   MINIO_VOLUMES       (기본: ${MINIO_MOUNT_DIR} 단일 노드, 2노드 분산 예시: http://192.168.0.18{1...2}:9000/mnt/data-01)
#   MINIO_OPTS          (기본: --address :9000 --console-address :9001)
#   MINIO_DISK          (기본: /dev/sdb)
#   MINIO_MOUNT_DIR     (기본: /mnt/data-01)
#   MINIO_FS_TYPE       (기본: ext4)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

MINIO_VERSION="${MINIO_VERSION:-latest}"
MINIO_REINSTALL="${MINIO_REINSTALL:-false}"

echo "============================================================"
echo "  [역할: minio] MinIO 오브젝트 스토리지 설치 및 설정"
echo "============================================================"

# 1. MinIO 시스템 계정 준비
echo "[1/5] minio-user 그룹 및 계정 준비..."
if ! getent group minio-user >/dev/null; then
    groupadd --system minio-user
fi
if ! id -u minio-user >/dev/null 2>&1; then
    useradd --system --gid minio-user --no-create-home --shell /usr/sbin/nologin minio-user
fi

MINIO_ROOT_USER="${MINIO_ROOT_USER:-}"
MINIO_ROOT_PASSWORD="${MINIO_ROOT_PASSWORD:-}"
MINIO_DISK="${MINIO_DISK:-/dev/sdb}"
MINIO_MOUNT_DIR="${MINIO_MOUNT_DIR:-/mnt/data-01}"
MINIO_FS_TYPE="${MINIO_FS_TYPE:-ext4}"
MINIO_VOLUMES="${MINIO_VOLUMES:-${MINIO_MOUNT_DIR}}"
MINIO_OPTS="${MINIO_OPTS:---address :9000 --console-address :9001}"

if [ ! -f /etc/default/minio ] && { [ -z "${MINIO_ROOT_USER}" ] || [ -z "${MINIO_ROOT_PASSWORD}" ]; }; then
    echo "[오류] MINIO_ROOT_USER와 MINIO_ROOT_PASSWORD를 지정해 주세요."
    exit 1
fi

case "${MINIO_DISK}" in
    *nvme*|*mmcblk*|*loop*) MINIO_PART="${MINIO_DISK}p1" ;;
    *)                      MINIO_PART="${MINIO_DISK}1" ;;
esac

echo "  DISK=${MINIO_DISK} -> ${MINIO_MOUNT_DIR} | VOLUMES=${MINIO_VOLUMES}"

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
    PART_TABLE="$(lsblk -dn -o PTTYPE "${MINIO_DISK}")"
    if [ -n "${PART_TABLE}" ]; then
        echo "[오류] 기존 파티션 테이블이 있어 데이터 보호를 위해 중단합니다."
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

if mountpoint -q "${MINIO_MOUNT_DIR}" && [ "$(findmnt -no UUID --mountpoint "${MINIO_MOUNT_DIR}")" != "${PART_UUID}" ]; then
    echo "[오류] ${MINIO_MOUNT_DIR}에 다른 디스크가 마운트되어 있습니다."
    exit 1
fi

FSTAB_LINE="UUID=${PART_UUID} ${MINIO_MOUNT_DIR} ${MOUNT_FS_TYPE} defaults,nofail 0 2"
if ! grep -Fxq -- "${FSTAB_LINE}" /etc/fstab; then
    awk -v mp="${MINIO_MOUNT_DIR}" '$2 != mp' /etc/fstab > /etc/fstab.tmp
    echo "${FSTAB_LINE}" >> /etc/fstab.tmp
    mv /etc/fstab.tmp /etc/fstab
    systemctl daemon-reload
fi

if ! mountpoint -q "${MINIO_MOUNT_DIR}"; then
    mount "${MINIO_MOUNT_DIR}"
fi
df -h "${MINIO_MOUNT_DIR}"

# 4. 최신 Go 다운로드 및 MinIO 바이너리 빌드/설치 (여유 공간이 큰 경로에서 임시 빌드 후 전량 정리)
echo "[4/5] MinIO(${MINIO_VERSION}) 바이너리 빌드 및 설치 확인..."
if [ ! -x /usr/local/bin/minio ] || [ "${MINIO_REINSTALL}" = "true" ]; then
    TMP_AVAIL="$(df -Pk /tmp | awk 'NR==2 {print $4}')"
    DATA_AVAIL="$(df -Pk "${MINIO_MOUNT_DIR}" | awk 'NR==2 {print $4}')"
    if [ "${DATA_AVAIL:-0}" -gt "${TMP_AVAIL:-0}" ]; then
        GO_BUILD_DIR="$(mktemp -d "${MINIO_MOUNT_DIR}/.minio-go-build.XXXXXX")"
    else
        GO_BUILD_DIR="$(mktemp -d /tmp/.minio-go-build.XXXXXX)"
    fi
    trap 'rm -rf "${GO_BUILD_DIR}"' EXIT
    GO_ARCH="$(dpkg --print-architecture)"
    GO_VER="$(curl -fsSL 'https://go.dev/VERSION?m=text' | head -n 1 | tr -d '\r\n')"
    echo "  - 공식 Go(${GO_VER}, ${GO_ARCH}) 다운로드 및 빌드 중 (경로: ${GO_BUILD_DIR})..."
    curl -fsSL "https://go.dev/dl/${GO_VER}.linux-${GO_ARCH}.tar.gz" | tar -C "${GO_BUILD_DIR}" -xz
    mkdir -p "${GO_BUILD_DIR}/gopath" "${GO_BUILD_DIR}/gocache" "${GO_BUILD_DIR}/tmp"
    CGO_ENABLED=0 \
        GOPATH="${GO_BUILD_DIR}/gopath" \
        GOCACHE="${GO_BUILD_DIR}/gocache" \
        GOTMPDIR="${GO_BUILD_DIR}/tmp" \
        "${GO_BUILD_DIR}/go/bin/go" install -ldflags="-s -w" "github.com/minio/minio@${MINIO_VERSION}"
    install -m 755 "${GO_BUILD_DIR}/gopath/bin/minio" /usr/local/bin/minio
    rm -rf "${GO_BUILD_DIR}"
    trap - EXIT
else
    echo "  - 기존 /usr/local/bin/minio 바이너리 확인 완료 (재설치 생략)"
fi

# 5. 클러스터 환경 설정 (/etc/default/minio) 및 systemd 서비스 등록
echo "[5/5] /etc/default/minio 설정 및 minio.service 시작..."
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

# 4. systemd 서비스 등록 및 시작
echo "[4/4] minio.service 등록 및 시작..."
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
echo "MinIO 설정 완료!"
echo "  - minio   : $(systemctl is-active minio)"
echo "  - 마운트  : ${MINIO_MOUNT_DIR} (${MINIO_PART})"
echo "  - 볼륨    : ${MINIO_VOLUMES}"
echo "  - 포트    : API :9000 / Console :9001"
