#!/usr/bin/env bash
# 역할: Apache Hive Standalone Metastore 4.1.0 설치 및 Spark 연동
# 사전 조건: 12-hadoop.sh로 Hadoop 설치, client는 13-spark.sh gateway까지 설치
# 사용법:
#   sudo bash 14-hive-metastore.sh server   # gw-01(또는 전용 메타 노드): Metastore + 로컬 MariaDB
#   sudo bash 14-hive-metastore.sh client   # gw-01: Spark 클라이언트 설정
#
# 주요 환경변수:
#   HIVE_ROLE             : server | client (기본: $1 또는 server)
#   HIVE_DB_PASSWORD      : 서버 필수 (sudo 실행 시 환경변수 전달 필요)
#   HIVE_DB_HOST          : 기본 127.0.0.1 (외부 DB는 DB 및 계정 사전 준비)
#   HIVE_METASTORE_HOST   : server 기본 $(hostname -s), client 기본 gw-01 (미지정 시 호스트명)
#   HIVE_FORCE_LIB_UPLOAD : HDFS 클라이언트 JAR 강제 갱신 (기본: false)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ROLE="${1:-${HIVE_ROLE:-server}}"
case "${ROLE}" in
    server|client) ;;
    *)
        echo "사용법: bash $0 [server|client]"
        exit 1
        ;;
esac

JAVA_HOME_DIR="/usr/lib/jvm/java-17-openjdk-amd64"
HADOOP_HOME="/opt/hadoop"
HADOOP_CONF_DIR="${HADOOP_HOME}/etc/hadoop"
SPARK_HOME="/opt/spark"
HIVE_METASTORE_VERSION="${HIVE_METASTORE_VERSION:-4.1.0}"
HIVE_HOME="/opt/hive-metastore"
HIVE_DIR="/opt/apache-hive-metastore-${HIVE_METASTORE_VERSION}-bin"
HIVE_METASTORE_PORT="${HIVE_METASTORE_PORT:-9083}"
HIVE_HEAP_MB="${HIVE_HEAP_MB:-320}"
HIVE_DB_HOST="${HIVE_DB_HOST:-127.0.0.1}"
HIVE_DB_PORT="${HIVE_DB_PORT:-3306}"
HIVE_DB_NAME="${HIVE_DB_NAME:-metastore}"
HIVE_DB_USER="${HIVE_DB_USER:-hive}"
MARIADB_JDBC_VERSION="${MARIADB_JDBC_VERSION:-3.5.11}"
HIVE_METASTORE_TGZ_URL="${HIVE_METASTORE_TGZ_URL:-https://archive.apache.org/dist/hive/hive-standalone-metastore-${HIVE_METASTORE_VERSION}/hive-standalone-metastore-${HIVE_METASTORE_VERSION}-bin.tar.gz}"
MARIADB_JDBC_URL="${MARIADB_JDBC_URL:-https://repo1.maven.org/maven2/org/mariadb/jdbc/mariadb-java-client/${MARIADB_JDBC_VERSION}/mariadb-java-client-${MARIADB_JDBC_VERSION}.jar}"

if [[ ! -d "${HADOOP_CONF_DIR}" ]] || ! id -u hadoop >/dev/null 2>&1; then
    echo "[오류] 먼저 12-hadoop.sh로 Hadoop과 hadoop 계정을 설치해 주세요."
    exit 1
fi

if [[ "${ROLE}" == "client" && ! -d "${SPARK_HOME}/conf" ]]; then
    echo "[오류] 먼저 13-spark.sh gateway로 Spark를 설치해 주세요."
    exit 1
fi

LOCAL_DB=false
if [[ "${HIVE_DB_HOST}" == "127.0.0.1" || "${HIVE_DB_HOST}" == "localhost" ]]; then
    LOCAL_DB=true
fi

# 자동 감지 전에 python3 설치 확인
NEED_PKGS=()
command -v python3 >/dev/null || NEED_PKGS+=(python3)
if [[ "${ROLE}" == "server" ]]; then
    command -v wget >/dev/null || NEED_PKGS+=(wget)
    if [[ "${LOCAL_DB}" == "true" ]] && ! command -v mariadbd >/dev/null; then
        NEED_PKGS+=(mariadb-server)
    fi
fi
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi

if [[ "${ROLE}" == "client" ]]; then
    echo "Spark Hive 클라이언트 설치 준비 완료!"
else
    # 1. Metastore 및 MariaDB JDBC 드라이버 설치
    echo "[1/6] Hive Metastore 및 JDBC 드라이버 설치 확인..."
    TMP_DIR="$(mktemp -d)"
    trap 'rm -rf -- "${TMP_DIR}"' EXIT
    if [[ ! -x "${HIVE_DIR}/bin/start-metastore" ]]; then
        wget --timeout=30 --tries=2 -qO "${TMP_DIR}/metastore.tgz" "${HIVE_METASTORE_TGZ_URL}"
        tar -xzf "${TMP_DIR}/metastore.tgz" -C /opt
        [[ -x "${HIVE_DIR}/bin/start-metastore" ]]
    fi
    ln -sfn "${HIVE_DIR}" "${HIVE_HOME}"
    JDBC_JAR="${HIVE_HOME}/lib/mariadb-java-client-${MARIADB_JDBC_VERSION}.jar"
    if [[ ! -s "${JDBC_JAR}" ]]; then
        wget --timeout=30 --tries=2 -qO "${TMP_DIR}/jdbc.jar" "${MARIADB_JDBC_URL}"
        install -m 0644 "${TMP_DIR}/jdbc.jar" "${JDBC_JAR}"
    fi
    chown -R hadoop:hadoop "${HIVE_DIR}"
    chown -h hadoop:hadoop "${HIVE_HOME}"
fi

if [[ "${ROLE}" == "server" && -z "${HIVE_DB_PASSWORD:-}" ]]; then
    echo "[오류] 서버 설치에 필요한 HIVE_DB_PASSWORD 환경변수를 설정해 주세요."
    exit 1
fi

# 00-common.sh 재실행으로 127.0.1.1 <hostname>이 복원된 경우 루프백 바인딩 충돌 방지
CUR_HOST="$(hostname -s)"
if grep -Eq "^127\.0\.1\.1[[:space:]]+${CUR_HOST}([[:space:]]|$)" /etc/hosts; then
    sed -i -E "s#^127\.0\.1\.1[[:space:]]+${CUR_HOST}([[:space:]]|\$).*#127.0.1.1\tlocalhost#" /etc/hosts
fi

# core-site.xml에서 fs.defaultFS(hdfs://host:port) 자동 감지
DETECTED_FS="$(python3 - "${HADOOP_CONF_DIR}/core-site.xml" <<'PY' 2>/dev/null || true
import sys, xml.etree.ElementTree as ET
tree = ET.parse(sys.argv[1])
for p in tree.getroot().findall("property"):
    n = p.findtext("name", "").strip()
    if n == "fs.defaultFS":
        print(p.findtext("value", "").strip())
        break
PY
)"
DETECTED_HOST=""
DETECTED_PORT=""
if [[ "${DETECTED_FS}" =~ ^hdfs://([^:/]+)(:([0-9]+))? ]]; then
    DETECTED_HOST="${BASH_REMATCH[1]}"
    DETECTED_PORT="${BASH_REMATCH[3]:-}"
fi

HADOOP_MASTER_HOST="${HADOOP_MASTER_HOST:-${DETECTED_HOST:-master-01}}"
HDFS_RPC_PORT="${HDFS_RPC_PORT:-${DETECTED_PORT:-9000}}"
HDFS_BASE_URI="hdfs://${HADOOP_MASTER_HOST}:${HDFS_RPC_PORT}"

if [[ "${ROLE}" == "server" ]]; then
    HIVE_METASTORE_HOST="${HIVE_METASTORE_HOST:-${CUR_HOST}}"
else
    HIVE_METASTORE_HOST="${HIVE_METASTORE_HOST:-gw-01}"
fi
HIVE_URI="thrift://${HIVE_METASTORE_HOST}:${HIVE_METASTORE_PORT}"

echo "============================================================"
echo "  [역할: hive-${ROLE}] Apache Hive Standalone Metastore ${HIVE_METASTORE_VERSION}"
echo "  HDFS=${HDFS_BASE_URI} | METASTORE=${HIVE_URI}"
echo "============================================================"

if [[ "${ROLE}" == "client" ]]; then
    echo "[1/2] Spark hive-site.xml 작성..."
    cat <<EOF > "${SPARK_HOME}/conf/hive-site.xml"
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <property>
        <name>hive.metastore.uris</name>
        <value>${HIVE_URI}</value>
    </property>
</configuration>
EOF
    chmod 0644 "${SPARK_HOME}/conf/hive-site.xml"

    echo "[2/2] spark-defaults.conf에 Hive 설정 반영..."
    python3 - "${SPARK_HOME}/conf/spark-defaults.conf" "${HDFS_BASE_URI}" "${HIVE_METASTORE_VERSION}" <<'PY'
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
hdfs, version = sys.argv[2:]
settings = {
    "spark.sql.catalogImplementation": "hive",
    "spark.sql.warehouse.dir": f"{hdfs}/warehouse",
    "spark.sql.hive.metastore.version": version,
    "spark.sql.hive.metastore.jars": "path",
    "spark.sql.hive.metastore.jars.path": f"{hdfs}/apps/hive-metastore-lib/*.jar",
    "spark.sql.sources.default": "parquet",
    "spark.sql.parquet.compression.codec": "snappy",
    "spark.sql.hive.convertMetastoreParquet": "true",
    "spark.sql.sources.partitionOverwriteMode": "dynamic",
    "spark.sql.session.timeZone": "Asia/Seoul",
    "spark.sql.parquet.outputTimestampType": "TIMESTAMP_MICROS",
}
lines = path.read_text().splitlines() if path.exists() else []
seen = set()
for i, line in enumerate(lines):
    key = re.split(r"[\s=:]", line.lstrip(), maxsplit=1)[0]
    if key in settings:
        lines[i] = f"{key:<44} {settings[key]}"
        seen.add(key)
for key, value in settings.items():
    if key not in seen:
        lines.append(f"{key:<44} {value}")
path.write_text("\n".join(lines) + "\n")
PY
    chown hadoop:hadoop "${SPARK_HOME}/conf/"{hive-site.xml,spark-defaults.conf}

    echo ""
    echo "Spark Hive 연동 설정 완료!"
    echo "  - Metastore  : ${HIVE_URI}"
    echo "  - 테스트 실행 : su - hadoop -c \"spark-sql -e 'SHOW DATABASES;'\""
    exit 0
fi

# 2. 로컬 MariaDB 설정 (외부 DB는 기존 계정 사용)
echo "[2/6] MariaDB 설정 확인..."
if [[ "${LOCAL_DB}" == "true" ]]; then
    systemctl enable --now mariadb
    # 비밀번호는 환경변수로 읽고 SQL은 표준 입력으로만 전달
    if ! python3 - "${HIVE_DB_NAME}" "${HIVE_DB_USER}" <<'PY' | mariadb --binary-mode --default-character-set=utf8mb4 2>/dev/null
import os
import sys

db = sys.argv[1].replace("`", "``")
user = sys.argv[2].replace("'", "''")
password = os.environ["HIVE_DB_PASSWORD"].replace("'", "''")
print("SET SESSION sql_mode = 'NO_BACKSLASH_ESCAPES';")
print(f"CREATE DATABASE IF NOT EXISTS `{db}` CHARACTER SET utf8mb4;")
grant_db = db.replace("_", r"\_").replace("%", r"\%")
for host in ("localhost", "127.0.0.1"):
    account = f"'{user}'@'{host}'"
    print(f"CREATE USER IF NOT EXISTS {account} IDENTIFIED BY '{password}';")
    print(f"ALTER USER {account} IDENTIFIED BY '{password}';")
    print(f"GRANT ALL PRIVILEGES ON `{grant_db}`.* TO {account};")
print("FLUSH PRIVILEGES;")
PY
    then
        # MariaDB 오류 출력에 비밀번호가 포함된 SQL이 남지 않도록 제한
        echo "[오류] MariaDB 데이터베이스 및 계정 설정에 실패했습니다. 접속 권한과 비밀번호 정책을 확인하세요."
        exit 1
    fi
fi

# 3. DB 비밀번호가 포함된 설정은 hadoop 계정만 읽도록 제한
echo "[3/6] metastore-site.xml 작성..."
JDBC_URL="jdbc:mariadb://${HIVE_DB_HOST}:${HIVE_DB_PORT}/${HIVE_DB_NAME}"
python3 - "${HDFS_BASE_URI}" "${JDBC_URL}" "${HIVE_DB_USER}" <<'PY' > "${TMP_DIR}/metastore-site.xml"
import os
import sys
import xml.etree.ElementTree as ET

settings = {
    "metastore.warehouse.dir": sys.argv[1] + "/warehouse",
    "javax.jdo.option.ConnectionURL": sys.argv[2],
    "javax.jdo.option.ConnectionDriverName": "org.mariadb.jdbc.Driver",
    "javax.jdo.option.ConnectionUserName": sys.argv[3],
    "javax.jdo.option.ConnectionPassword": os.environ["HIVE_DB_PASSWORD"],
    "metastore.task.threads.always": "org.apache.hadoop.hive.metastore.events.EventCleanerTask",
    "metastore.expression.proxy": "org.apache.hadoop.hive.metastore.DefaultPartitionExpressionProxy",
}
root = ET.Element("configuration")
for name, value in settings.items():
    prop = ET.SubElement(root, "property")
    ET.SubElement(prop, "name").text = name
    ET.SubElement(prop, "value").text = value
ET.indent(root, space="    ")
ET.ElementTree(root).write(sys.stdout.buffer, encoding="utf-8", xml_declaration=True)
PY
unset HIVE_DB_PASSWORD
install -m 0600 -o hadoop -g hadoop "${TMP_DIR}/metastore-site.xml" "${HIVE_HOME}/conf/metastore-site.xml"

# 4. 기존 스키마 확인 후 최초 1회 초기화
echo "[4/6] Metastore 스키마 확인..."
SCHEMA_TOOL=(runuser -u hadoop -- env JAVA_HOME="${JAVA_HOME_DIR}" HADOOP_HOME="${HADOOP_HOME}"
    HADOOP_CONF_DIR="${HADOOP_CONF_DIR}" "${HIVE_HOME}/bin/schematool" -dbType mysql)
if ! "${SCHEMA_TOOL[@]}" -info >/dev/null 2>&1; then
    "${SCHEMA_TOOL[@]}" -initSchema
fi

# 5. systemd 서비스 등록 및 기동 확인
echo "[5/6] hive-metastore.service(:${HIVE_METASTORE_PORT}) 등록..."
cat <<EOF > /etc/systemd/system/hive-metastore.service
[Unit]
Description=Apache Hive Standalone Metastore
After=network-online.target mariadb.service
Wants=network-online.target

[Service]
Type=simple
User=hadoop
Group=hadoop
Environment=JAVA_HOME=${JAVA_HOME_DIR}
Environment=HADOOP_HOME=${HADOOP_HOME}
Environment=HADOOP_CONF_DIR=${HADOOP_CONF_DIR}
Environment=HADOOP_HEAPSIZE=${HIVE_HEAP_MB}
ExecStart=${HIVE_HOME}/bin/start-metastore -p ${HIVE_METASTORE_PORT}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable hive-metastore
systemctl restart hive-metastore

READY=false
for (( i=0; i<45; i++ )); do
    if systemctl is-active --quiet hive-metastore && ss -ltn | grep -q ":${HIVE_METASTORE_PORT} "; then
        READY=true
        break
    fi
    sleep 1
done
if [[ "${READY}" != "true" ]]; then
    echo "[오류] Hive Metastore(:${HIVE_METASTORE_PORT})가 기동되지 않았습니다. journalctl -u hive-metastore를 확인하세요."
    exit 1
fi

# 6. HDFS 웨어하우스 준비 및 Spark용 클라이언트 JAR 업로드
echo "[6/6] HDFS /warehouse 준비 및 Metastore JAR 업로드..."
su - hadoop -c "source /etc/profile.d/hadoop.sh && \
    hdfs dfs -mkdir -p '${HDFS_BASE_URI}/warehouse' '${HDFS_BASE_URI}/apps/hive-metastore-lib' && \
    hdfs dfs -chmod 1777 '${HDFS_BASE_URI}/warehouse'"

if [[ "${HIVE_FORCE_LIB_UPLOAD:-false}" == "true" ]]; then
    su - hadoop -c "source /etc/profile.d/hadoop.sh && \
        hdfs dfs -rm -f '${HDFS_BASE_URI}/apps/hive-metastore-lib/*.jar' >/dev/null 2>&1 || true && \
        hdfs dfs -put -f ${HIVE_HOME}/lib/*.jar '${HDFS_BASE_URI}/apps/hive-metastore-lib/'"
elif ! su - hadoop -c "source /etc/profile.d/hadoop.sh && hdfs dfs -ls '${HDFS_BASE_URI}/apps/hive-metastore-lib/*.jar'" >/dev/null 2>&1; then
    su - hadoop -c "source /etc/profile.d/hadoop.sh && hdfs dfs -put -f ${HIVE_HOME}/lib/*.jar '${HDFS_BASE_URI}/apps/hive-metastore-lib/'"
else
    echo "  - HDFS에 JAR가 이미 존재해 업로드를 건너뜁니다(강제 갱신: HIVE_FORCE_LIB_UPLOAD=true)."
fi

echo ""
echo "Hive Metastore 설치 완료!"
echo "  - 상태       : $(systemctl is-active hive-metastore)"
echo "  - Metastore  : ${HIVE_URI}"
echo "  - 웨어하우스 : ${HDFS_BASE_URI}/warehouse"
