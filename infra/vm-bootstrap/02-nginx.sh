#!/usr/bin/env bash
# 역할: Nginx 및 미디어 서빙 환경 설치 및 설정
# 선택 환경변수:
#   SHORTS_SMB_HOST  (예: 192.168.0.161 또는 192.168.0.162)
#   SMB_USER         (예: playdata)
#   SMB_PASSWORD     (호스트 공유 비밀번호)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: nginx] Nginx 및 미디어 서빙 환경 설치"
echo "============================================================"

NGINX_MEDIA_MODE="${NGINX_MEDIA_MODE:-minio}"
MINIO_UPSTREAM_HOSTS="${MINIO_UPSTREAM_HOSTS:-192.168.0.161:9000,192.168.0.162:9000}"
MINIO_MEDIA_BUCKET="${MINIO_MEDIA_BUCKET:-enshora-media}"
if [[ "${NGINX_MEDIA_MODE}" != minio && "${NGINX_MEDIA_MODE}" != smb ]]; then
    echo "[오류] NGINX_MEDIA_MODE는 minio 또는 smb여야 합니다."
    exit 1
fi

echo "[1/2] nginx, rsync 설치..."
apt-get update
apt-get install -y nginx rsync
install -d -o www-data -g www-data /var/cache/nginx/minio
if [[ "${NGINX_MEDIA_MODE}" == smb || -n "${SHORTS_SMB_HOST:-}" ]]; then
    apt-get install -y cifs-utils
fi

# 2. 웹 루트 및 미디어 디렉터리 생성
echo "[2/2] /var/www/html, /srv/media 디렉터리 생성..."
mkdir -p /var/www/html /srv/media/replays /srv/media/live-loops /srv/media/shorts
chmod 755 /var/www/html /srv/media /srv/media/replays /srv/media/live-loops
if ! mountpoint -q /srv/media/shorts; then
    chmod 755 /srv/media/shorts
fi

echo "============================================================"
echo "  [역할: nginx] Nginx 및 미디어 서빙 환경 설정"
echo "============================================================"

# 1. 저장소 Nginx 설정 반영 (infra/nginx/ 스냅샷 우선 적용)
echo "[1/2] Nginx 설정 반영..."
if [ -f /tmp/vm-bootstrap/nginx.conf ]; then
    if ! cmp -s /tmp/vm-bootstrap/nginx.conf /etc/nginx/nginx.conf; then
        cp /etc/nginx/nginx.conf /etc/nginx/nginx.conf.bak.$(date +%Y%m%d%H%M%S) 2>/dev/null || true
        cp /tmp/vm-bootstrap/nginx.conf /etc/nginx/nginx.conf
    fi
fi

if [ -f /tmp/vm-bootstrap/default ]; then
    if ! cmp -s /tmp/vm-bootstrap/default /etc/nginx/sites-available/default; then
        cp /etc/nginx/sites-available/default /etc/nginx/sites-available/default.bak.$(date +%Y%m%d%H%M%S) 2>/dev/null || true
        cp /tmp/vm-bootstrap/default /etc/nginx/sites-available/default
    fi
else
    generate_site() {
        if [ "${NGINX_MEDIA_MODE}" = minio ]; then
            IFS=',' read -ra hosts <<< "${MINIO_UPSTREAM_HOSTS}"
            echo 'upstream minio_media {'
            for host in "${hosts[@]}"; do
                printf '    server %s max_fails=2 fail_timeout=10s;\n' "${host}"
            done
            echo '}'
        fi
        cat <<'EOF'
server {
    listen 80 default_server;
    listen [::]:80 default_server;

    root /var/www/html;
    index index.html index.htm;
    server_name _;

    location / {
        try_files $uri $uri/ /index.html;
    }

EOF
        if [ "${NGINX_MEDIA_MODE}" = minio ]; then
            for dir in replays live-loops products clips; do
                cat <<EOF
    location ^~ /media/${dir}/ {
        proxy_pass http://minio_media/${MINIO_MEDIA_BUCKET}/${dir}/;
        proxy_http_version 1.1;
        proxy_set_header Host ${hosts[0]};
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_hide_header x-amz-request-id;
        proxy_hide_header x-amz-id-2;
    }

EOF
            done
        else
            cat <<'EOF'
    location ^~ /media/replays/ {
        root /srv;
        try_files $uri =404;
    }

    location ^~ /media/live-loops/ {
        root /srv;
        try_files $uri =404;
    }

EOF
        fi
        if [[ "${NGINX_MEDIA_MODE}" == smb || -n "${SHORTS_SMB_HOST:-}" ]]; then
            cat <<'EOF'
    location ^~ /media/shorts/ {
        sendfile off;
        root /srv;
        try_files $uri =404;
    }

EOF
        fi
        cat <<'EOF'
    location ^~ /assets/ {
        try_files $uri =404;
    }

    location ^~ /enshora/assets/ {
        try_files $uri =404;
    }

    location ~ ^/api(?:/|$) {
        try_files $uri $uri/ =404;
    }
}
EOF
    }
    generate_site > /etc/nginx/sites-available/default
fi
ln -sfn /etc/nginx/sites-available/default /etc/nginx/sites-enabled/default

nginx -t
systemctl enable --now nginx
systemctl reload nginx

# 2. 쇼츠 SMB 공유 마운트 (SHORTS_SMB_HOST 지정 시)
if [ -n "${SHORTS_SMB_HOST:-}" ]; then
    echo "[2/2] 쇼츠 SMB 마운트 설정 (//${SHORTS_SMB_HOST}/shorts -> /srv/media/shorts)..."
    REMOUNT=false
    if [ -n "${SMB_USER:-}" ] && [ -n "${SMB_PASSWORD:-}" ]; then
        if ! cmp -s /etc/smb-shorts.cred - <<EOF
username=${SMB_USER}
password=${SMB_PASSWORD}
EOF
        then
            umask 077
            printf 'username=%s\npassword=%s\n' "${SMB_USER}" "${SMB_PASSWORD}" > /etc/smb-shorts.cred
            umask 022
            REMOUNT=true
        fi
        chmod 600 /etc/smb-shorts.cred
    fi

    if [ -f /etc/smb-shorts.cred ]; then
        FSTAB_LINE="//${SHORTS_SMB_HOST}/shorts /srv/media/shorts cifs ro,vers=3.0,credentials=/etc/smb-shorts.cred,uid=www-data,gid=www-data,file_mode=0444,dir_mode=0555,_netdev,nofail,x-systemd.automount 0 0"
        if ! grep -Fxq -- "${FSTAB_LINE}" /etc/fstab; then
            awk '$2 != "/srv/media/shorts"' /etc/fstab > /etc/fstab.tmp
            echo "${FSTAB_LINE}" >> /etc/fstab.tmp
            mv /etc/fstab.tmp /etc/fstab
            systemctl daemon-reload
            REMOUNT=true
        fi
        if [ "${REMOUNT}" = true ] && mountpoint -q /srv/media/shorts; then
            umount -l /srv/media/shorts
        fi
        if ! findmnt -rn -t cifs -S "//${SHORTS_SMB_HOST}/shorts" -M /srv/media/shorts >/dev/null; then
            mount /srv/media/shorts
        fi
    else
        echo "[오류] /etc/smb-shorts.cred가 없습니다. SMB_USER와 SMB_PASSWORD를 함께 지정하세요."
        exit 1
    fi
else
    echo "[2/2] SHORTS_SMB_HOST 미지정 — 쇼츠 SMB 마운트 설정은 건너뜁니다."
fi

echo "Nginx 설정 완료: $(systemctl is-active nginx)"
