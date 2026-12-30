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

echo "============================================================"
echo "  [공통 세팅] IP=${VM_IP}/24 | GW=${GATEWAY} | HOST=${VM_HOSTNAME}"
echo "============================================================"

# 1. netplan 고정 IP 및 게이트웨이 설정
cat <<EOF > /etc/netplan/50-cloud-init.yaml
network:
  version: 2
  ethernets:
    ens33:
      dhcp4: false
      addresses:
        - ${VM_IP}/24
      routes:
        - to: default
          via: ${GATEWAY}
      nameservers:
        addresses:
          - 8.8.8.8
          - 1.1.1.1
EOF
chmod 600 /etc/netplan/50-cloud-init.yaml

echo "[1/3] netplan 적용 중..."
netplan apply

# 2. /etc/hostname 수정 및 즉시 반영
echo "[2/3] 호스트명 변경 중 (${VM_HOSTNAME})..."
echo "${VM_HOSTNAME}" > /etc/hostname
hostname "${VM_HOSTNAME}"

if grep -q '^127\.0\.1\.1' /etc/hosts; then
    sed -i "s|^127\.0\.1\.1.*|127.0.1.1 ${VM_HOSTNAME}|" /etc/hosts
else
    echo "127.0.1.1 ${VM_HOSTNAME}" >> /etc/hosts
fi

# 3. SSH 서비스 활성화 (필요 시 Jenkins 배포용 root SSH 허용) 및 디스크 동기화
echo "[3/3] SSH 서비스 활성화 확인..."
systemctl enable --now ssh

if [ "${ALLOW_ROOT_SSH:-false}" = "true" ]; then
    echo "  - Jenkins 배포용 root SSH 로그인 허용 설정 (/etc/ssh/sshd_config.d/00-root-login.conf)..."
    mkdir -p /etc/ssh/sshd_config.d
    cat <<'EOF' > /etc/ssh/sshd_config.d/00-root-login.conf
PermitRootLogin yes
PasswordAuthentication yes
EOF
    chmod 644 /etc/ssh/sshd_config.d/00-root-login.conf
    sshd -t
    systemctl reload ssh || systemctl restart ssh
fi

# 4. 기본 LVM 루트 볼륨 미할당 공간 자동 확장 (basevm 10GB -> 전체 디스크 확장, 멱등)
if [ -b /dev/ubuntu-vg/ubuntu-lv ] && command -v vgs >/dev/null 2>&1; then
    VG_FREE_BYTES="$(vgs --noheadings --units b --nosuffix -o vg_free ubuntu-vg 2>/dev/null | tr -d ' ' || echo 0)"
    if [ "${VG_FREE_BYTES:-0}" -gt 0 ] 2>/dev/null; then
        echo "[4/4] LVM 루트 볼륨 미할당 공간 자동 확장 중..."
        lvextend -r -l +100%FREE /dev/ubuntu-vg/ubuntu-lv >/dev/null
    fi
fi

sync

echo ""
echo "공통 세팅 완료!"
echo "  - 호스트명: $(cat /etc/hostname)"
echo "  - IP 주소 : $(ip -4 -o addr show ens33 | awk '{print $4}')"
echo "  - SSH 상태: $(systemctl is-active ssh || systemctl is-active ssh.socket)"
