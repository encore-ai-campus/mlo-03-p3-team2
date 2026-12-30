#!/usr/bin/env bash
# 역할: MariaDB 설치 및 설정
# 선택 환경변수:
#   DB_NAME     (기본: enshora)
#   DB_USER     (예: team)
#   DB_PASSWORD (계정 비밀번호 — 미지정 시 계정 생성은 건너뜀)
#   INIT_SCHEMA (기본: true, 빈 DB에만 적용)
#   SCHEMA_SQL  (기본: /tmp/vm-bootstrap/001_schema.sql)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [ "$(id -u)" -ne 0 ]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: db] MariaDB 설치"
echo "============================================================"

# 1. MariaDB 설치
echo "[1/1] mariadb-server 설치..."
apt-get update
apt-get install -y mariadb-server

DB_NAME="${DB_NAME:-enshora}"
DB_USER="${DB_USER:-}"
DB_PASSWORD="${DB_PASSWORD:-}"
INIT_SCHEMA="${INIT_SCHEMA:-true}"
SCHEMA_SQL="${SCHEMA_SQL:-/tmp/vm-bootstrap/001_schema.sql}"

echo "============================================================"
echo "  [역할: db] MariaDB 설정 - DB=${DB_NAME}"
echo "============================================================"

# 1. 외부 접속 허용 (bind-address = 0.0.0.0)
echo "[1/2] bind-address = 0.0.0.0 설정..."
CONF_FILE="/etc/mysql/mariadb.conf.d/50-server.cnf"
if grep -qE '^[[:space:]]*bind-address' "${CONF_FILE}"; then
    sed -i -E 's|^[[:space:]]*bind-address.*|bind-address            = 0.0.0.0|' "${CONF_FILE}"
else
    echo "bind-address            = 0.0.0.0" >> "${CONF_FILE}"
fi

systemctl enable mariadb
systemctl restart mariadb

# 2. 데이터베이스 및 계정 생성
echo "[2/2] 데이터베이스(${DB_NAME}) 생성..."
mariadb -e "CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

if [ -n "${DB_USER}" ] && [ -n "${DB_PASSWORD}" ]; then
    echo "  - 계정 '${DB_USER}'@'%' 생성 및 권한 부여..."
    SQL_PASS="${DB_PASSWORD//\'/\'\'}"
    mariadb -e "CREATE USER IF NOT EXISTS '${DB_USER}'@'%' IDENTIFIED BY '${SQL_PASS}';"
    mariadb -e "ALTER USER '${DB_USER}'@'%' IDENTIFIED BY '${SQL_PASS}';"
    mariadb -e "GRANT ALL PRIVILEGES ON \`${DB_NAME}\`.* TO '${DB_USER}'@'%';"
    mariadb -e "FLUSH PRIVILEGES;"
else
    echo "  - [안내] DB_USER / DB_PASSWORD 환경변수가 없어 계정 생성은 건너뛰었습니다."
    echo "           필요 시 mariadb에서 CREATE USER / GRANT를 실행하세요."
fi

if [ "${INIT_SCHEMA}" = "true" ] && [ -f "${SCHEMA_SQL}" ]; then
    count_tables() {
        mariadb -N -B -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='${DB_NAME}';"
    }
    table_count=$(count_tables)
    if [ "${table_count}" = "0" ]; then
        mariadb "${DB_NAME}" < "${SCHEMA_SQL}"
        table_count=$(count_tables)
        echo "  - 스키마 적용 완료: ${DB_NAME} 테이블 ${table_count}개"
    else
        echo "  - 기존 테이블 ${table_count}개를 유지하고 스키마 초기화를 건너뜁니다."
    fi
fi

echo "MariaDB 설정 완료: $(systemctl is-active mariadb)"
