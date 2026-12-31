#!/usr/bin/env bash
# 새 VM 공통 초기 세팅 스크립트 (root 권한으로 실행)
# 사용법:
#   sudo bash 00-common.sh <고정IP> <호스트명> [게이트웨이]
# 예시:
#   sudo bash 00-common.sh 192.168.0.167 fastapi-01 192.168.0.1

set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요. (예: sudo su - root 후 실행)"
    exit 1
fi

if [ "$#" -lt 2 ]; then
    echo "사용법: bash $0 <고정IP> <호스트명> [게이트웨이(기본: 192.168.0.1)]"
    exit 1
fi

VM_IP="$1"
VM_HOSTNAME="$2"
GATEWAY="${3:-192.168.0.1}"
NET_PREFIX="${NET_PREFIX-24}"
DNS_SERVERS="${DNS_SERVERS-8.8.8.8,1.1.1.1}"

if [[ ! $NET_PREFIX =~ ^([89]|[12][0-9]|30)$ ]]; then
    echo "Invalid NET_PREFIX (8..30)" >&2
    exit 1
fi
octet='(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])'
ipv4="$octet([.]$octet){3}"
if [[ ! $DNS_SERVERS =~ ^$ipv4(,$ipv4)*$ ]]; then
    echo "Invalid DNS_SERVERS" >&2
    exit 1
fi

echo "============================================================"
echo "  [공통 세팅] IP=${VM_IP}/${NET_PREFIX} | GW=${GATEWAY} | HOST=${VM_HOSTNAME}"
echo "============================================================"

# 1. netplan 고정 IP 및 게이트웨이 설정
NIC="$(ip -o link show | awk -F ': ' '$2 ~ /^(en|eth)/ {split($2, a, "@"); print a[1]; exit}')"
NIC="${NIC:-ens33}"
echo "[1/5] netplan 적용 중 (${NIC})..."
if [ -d /etc/cloud/cloud.cfg.d ]; then
    echo 'network: {config: disabled}' > /etc/cloud/cloud.cfg.d/99-disable-network-config.cfg
fi
cat <<EOF > /etc/netplan/50-cloud-init.yaml
network:
  version: 2
  ethernets:
    ${NIC}:
      dhcp4: false
      addresses:
        - ${VM_IP}/${NET_PREFIX}
      routes:
        - to: default
          via: ${GATEWAY}
      nameservers:
        addresses: [${DNS_SERVERS//,/, }]
EOF
chmod 600 /etc/netplan/50-cloud-init.yaml

netplan apply

# 2. /etc/hostname 수정 및 즉시 반영
echo "[2/5] 호스트명 변경 중 (${VM_HOSTNAME})..."
echo "${VM_HOSTNAME}" > /etc/hostname
hostname "${VM_HOSTNAME}"

if grep -q '^127\.0\.1\.1' /etc/hosts; then
    sed -i "s|^127\.0\.1\.1.*|127.0.1.1 ${VM_HOSTNAME}|" /etc/hosts
else
    echo "127.0.1.1 ${VM_HOSTNAME}" >> /etc/hosts
fi

# 3. SSH 서비스 활성화 (필요 시 Jenkins 배포용 root SSH 허용)
echo "[3/5] SSH 서비스 활성화 확인..."
systemctl enable --now ssh

if [ "${ALLOW_ROOT_SSH:-false}" = "true" ]; then
    echo "  - Jenkins 배포용 root SSH 로그인 허용 설정 (/etc/ssh/sshd_config.d/00-root-login.conf)..."
    if [ -n "${ROOT_PASSWORD:-}" ]; then
        printf 'root:%s\n' "${ROOT_PASSWORD}" | chpasswd
    fi
    unset ROOT_PASSWORD
    if [ -f /root/.ssh/authorized_keys ]; then
        sed -i -E '/^.*command=".*Please login as the user /s/^.*" (ssh-(rsa|ed25519)|ecdsa-sha2-)/\1/' /root/.ssh/authorized_keys
    fi
    mkdir -p /etc/ssh/sshd_config.d
    cat <<'EOF' > /etc/ssh/sshd_config.d/00-root-login.conf
PermitRootLogin yes
PasswordAuthentication yes
EOF
    chmod 644 /etc/ssh/sshd_config.d/00-root-login.conf
    sshd -t && systemctl reload ssh || exit 1
fi

# 4. 메모리 사용량 절감 및 apt 잠금 충돌 방지
if [ "${SKIP_COMMON_PACKAGES:-false}" != "true" ]; then
    echo "[4/5] 불필요한 서비스 및 타이머 비활성화 중..."
    for unit in multipathd.socket multipathd.service ModemManager.service udisks2.service \
        apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service fwupd-refresh.timer; do
        if systemctl cat "$unit" >/dev/null 2>&1; then
            systemctl disable --now "$unit" || true
        fi
    done
fi

# 5. 기본 LVM 루트 볼륨 미할당 공간 자동 확장 (basevm 10GB -> 전체 디스크 확장, 멱등)
echo "[5/5] 루트 볼륨 및 공통 패키지 확인 중..."
if [ -b /dev/ubuntu-vg/ubuntu-lv ] && command -v vgs >/dev/null 2>&1; then
    VG_FREE_BYTES="$(vgs --noheadings --units b --nosuffix -o vg_free ubuntu-vg 2>/dev/null | tr -d ' ' || echo 0)"
    if [ "${VG_FREE_BYTES:-0}" -gt 0 ] 2>/dev/null; then
        echo "  - LVM 루트 볼륨 미할당 공간 자동 확장 중..."
        lvextend -r -l +100%FREE /dev/ubuntu-vg/ubuntu-lv >/dev/null
    fi
fi

if [ "${SKIP_COMMON_PACKAGES:-false}" != "true" ]; then
    packages=(
        net-tools dnsutils iputils-ping netcat-openbsd traceroute curl wget ufw
        vim nano less file tree jq zip unzip rsync git
        htop lsof psmisc sysstat lvm2 parted pv socat bc cron tmux
        ca-certificates gnupg apt-transport-https software-properties-common python3
    )
    missing=()
    for pkg in "${packages[@]}"; do
        if ! dpkg -s "$pkg" 2>/dev/null | grep -E '^Status: [^ ]+ ok installed$' >/dev/null; then
            missing+=("$pkg")
        fi
    done
    if [ "${#missing[@]}" -gt 0 ]; then
        echo "  - 누락된 공통 패키지 설치 중: ${missing[*]}"
        export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l
        apt-get -o DPkg::Lock::Timeout=120 update
        apt-get -o DPkg::Lock::Timeout=120 install -y --no-install-recommends "${missing[@]}"
        apt-get clean
    fi
fi

sync

echo ""
echo "공통 세팅 완료!"
echo "  - 호스트명: $(cat /etc/hostname)"
echo "  - IP 주소 : $(ip -4 -o addr show "$NIC" | awk '{print $4}')"
echo "  - SSH 상태: $(systemctl is-active ssh || systemctl is-active ssh.socket)"
