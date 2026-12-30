#!/usr/bin/env bash
# 역할: Apache Spark 4.1.4 설치 (YARN 연동 — gateway / history / worker 셔플 서비스)
# 사전 조건: 12-hadoop.sh로 Hadoop(HDFS/YARN)이 설치되어 있어야 합니다.
# 사용법:
#   sudo bash 13-spark.sh gateway   # gw-01: Spark 클라이언트 + spark-defaults.conf + HDFS spark-jars.zip 업로드
#   sudo bash 13-spark.sh history   # master-01: Spark History Server (systemd, :18080)
#   sudo bash 13-spark.sh worker    # worker-01~03: YARN 외부 셔플 서비스 JAR 배치 + yarn-site.xml 반영 + NM 재기동 (:7337)
#
# 주요 환경변수:
#   SPARK_ROLE            : gateway | history | worker (기본: $1 또는 gateway)
#   SPARK_VERSION         : 기본 4.1.4
#   SPARK_INSTALL_KAFKA_CONNECTOR : gateway에 Kafka 커넥터 설치 여부 (기본: true)
#   SPARK_SCALA_VERSION   : Spark용 Scala 바이너리 버전 (기본: 2.13)
#   KAFKA_CLIENTS_VERSION : Kafka 클라이언트 버전 (기본: 3.9.1)
#   COMMONS_POOL2_VERSION : Commons Pool2 버전 (기본: 2.12.1)
#   MAVEN_REPO_URL        : Maven 저장소 주소 (기본: https://repo1.maven.org/maven2)
#   HADOOP_MASTER_HOST    : 기본 core-site.xml의 fs.defaultFS 호스트 자동 감지 (실패 시 master-01)
#   HDFS_RPC_PORT         : 기본 core-site.xml의 fs.defaultFS 포트 자동 감지 (실패 시 9000)
#   SPARK_HISTORY_HOST    : History Server 호스트명 (기본: HADOOP_MASTER_HOST)
#   SPARK_HISTORY_PORT    : 기본 18080
#   SPARK_DRIVER_MEMORY   : 기본 512m
#   SPARK_EXECUTOR_MEMORY : 기본 512m
#   SPARK_EXECUTOR_CORES  : 기본 1
#   SPARK_MAX_EXECUTORS   : 기본 2
#   SPARK_DAEMON_MEMORY   : History Server 힙 메모리 (기본: 384m)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ROLE="${1:-${SPARK_ROLE:-gateway}}"
case "${ROLE}" in
    gateway|history|worker) ;;
    *)
        echo "사용법: bash $0 [gateway|history|worker]"
        exit 1
        ;;
esac

JAVA_HOME_DIR="/usr/lib/jvm/java-17-openjdk-amd64"
HADOOP_HOME="/opt/hadoop"
HADOOP_CONF_DIR="${HADOOP_HOME}/etc/hadoop"
SPARK_VERSION="${SPARK_VERSION:-4.1.4}"
SPARK_INSTALL_KAFKA_CONNECTOR="${SPARK_INSTALL_KAFKA_CONNECTOR:-true}"
SPARK_SCALA_VERSION="${SPARK_SCALA_VERSION:-2.13}"
KAFKA_CLIENTS_VERSION="${KAFKA_CLIENTS_VERSION:-3.9.1}"
COMMONS_POOL2_VERSION="${COMMONS_POOL2_VERSION:-2.12.1}"
MAVEN_REPO_URL="${MAVEN_REPO_URL:-https://repo1.maven.org/maven2}"
SPARK_DIR="/opt/spark-${SPARK_VERSION}-bin-hadoop3"
SPARK_HOME="/opt/spark"

SPARK_MIRROR_URL="${SPARK_TGZ_URL:-https://mirror.navercorp.com/apache/spark/spark-${SPARK_VERSION}/spark-${SPARK_VERSION}-bin-hadoop3.tgz}"
SPARK_OFFICIAL_URL="https://downloads.apache.org/spark/spark-${SPARK_VERSION}/spark-${SPARK_VERSION}-bin-hadoop3.tgz"
SPARK_ARCHIVE_URL="https://archive.apache.org/dist/spark/spark-${SPARK_VERSION}/spark-${SPARK_VERSION}-bin-hadoop3.tgz"

if [[ ! -d "${HADOOP_CONF_DIR}" ]] || ! id -u hadoop >/dev/null 2>&1; then
    echo "[오류] 먼저 12-hadoop.sh로 Hadoop과 hadoop 계정을 설치해 주세요."
    exit 1
fi

# Ubuntu LVM 여유 공간 자동 확장 (기본: false, 구 10GB 베이스 이미지 등 필요 시 AUTO_EXTEND_LVM=true로 opt-in)
if [[ "${AUTO_EXTEND_LVM:-false}" == "true" ]] && [[ -b /dev/ubuntu-vg/ubuntu-lv ]] && command -v lvextend >/dev/null 2>&1; then
    if [[ "$(vgs --noheadings --units m --nosuffix -o vg_free ubuntu-vg 2>/dev/null | awk '{printf "%d", $1}')" -gt 100 ]]; then
        echo "[사전] ubuntu-vg 여유 공간을 루트 볼륨에 자동 확장합니다..."
        lvextend -r -l +100%FREE /dev/ubuntu-vg/ubuntu-lv >/dev/null 2>&1 || true
    fi
fi

# 1. 필수 패키지 확인 (wget, python3; gateway 모드만 zip 추가)
echo "[1/5] 필수 패키지 확인..."
NEED_PKGS=()
command -v wget >/dev/null || NEED_PKGS+=(wget)
command -v python3 >/dev/null || NEED_PKGS+=(python3)
if [[ "${ROLE}" == "gateway" ]] && ! command -v zip >/dev/null; then
    NEED_PKGS+=(zip)
fi
if [[ "${#NEED_PKGS[@]}" -gt 0 ]]; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y "${NEED_PKGS[@]}"
fi

# 2. Spark 다운로드 및 설치 (/opt/spark)
echo "[2/5] Apache Spark ${SPARK_VERSION} 설치 확인..."
TMP_DIR="$(mktemp -d)"
trap 'rm -rf -- "${TMP_DIR}"' EXIT
if [[ ! -x "${SPARK_DIR}/bin/spark-submit" ]]; then
    if ! wget --timeout=15 --tries=2 -qO "${TMP_DIR}/spark.tgz" "${SPARK_MIRROR_URL}"; then
        echo "  - Naver 미러 실패 — Apache 공식 서버에서 다운로드합니다..."
        if ! wget --timeout=15 --tries=2 -qO "${TMP_DIR}/spark.tgz" "${SPARK_OFFICIAL_URL}"; then
            echo "  - 공식 서버 실패 — Apache 보관 서버에서 다운로드합니다..."
            wget --timeout=30 --tries=2 -qO "${TMP_DIR}/spark.tgz" "${SPARK_ARCHIVE_URL}"
        fi
    fi
    tar -xzf "${TMP_DIR}/spark.tgz" -C /opt
    [[ -x "${SPARK_DIR}/bin/spark-submit" ]]
fi
ln -sfn "${SPARK_DIR}" "${SPARK_HOME}"
chown -R hadoop:hadoop "${SPARK_DIR}"
chown -h hadoop:hadoop "${SPARK_HOME}"

if [[ "${ROLE}" == "gateway" && "${SPARK_INSTALL_KAFKA_CONNECTOR}" == "true" ]]; then
    install_maven_jar() {
        local group_path="$1" artifact="$2" version="$3"
        local jar="${artifact}-${version}.jar"
        if [[ -f "${SPARK_HOME}/jars/${jar}" ]]; then
            return 0
        fi

        echo "  - ${jar} 다운로드..."
        wget --timeout=30 --tries=2 -O "${TMP_DIR}/${jar}" \
            "${MAVEN_REPO_URL%/}/${group_path}/${artifact}/${version}/${jar}"
        install -m 0644 -o hadoop -g hadoop "${TMP_DIR}/${jar}" "${SPARK_HOME}/jars/"
    }

    install_maven_jar org/apache/spark "spark-sql-kafka-0-10_${SPARK_SCALA_VERSION}" "${SPARK_VERSION}"
    install_maven_jar org/apache/spark "spark-token-provider-kafka-0-10_${SPARK_SCALA_VERSION}" "${SPARK_VERSION}"
    install_maven_jar org/apache/kafka kafka-clients "${KAFKA_CLIENTS_VERSION}"
    install_maven_jar org/apache/commons commons-pool2 "${COMMONS_POOL2_VERSION}"
fi

# 3. 환경변수 설정 (/etc/profile.d/spark.sh 및 /home/hadoop/.bashrc)
echo "[3/5] 환경변수 설정 (/etc/profile.d/spark.sh)..."
cat <<EOF > /etc/profile.d/spark.sh
export SPARK_HOME=${SPARK_HOME}
export PATH=\$PATH:\$SPARK_HOME/bin:\$SPARK_HOME/sbin
EOF
chmod 0644 /etc/profile.d/spark.sh

BASHRC_LINE='[ -f /etc/profile.d/spark.sh ] && . /etc/profile.d/spark.sh'
if ! grep -Fqx "${BASHRC_LINE}" /home/hadoop/.bashrc; then
    printf '\n%s\n' "${BASHRC_LINE}" >> /home/hadoop/.bashrc
    chown hadoop:hadoop /home/hadoop/.bashrc
fi

if [[ "${ROLE}" == "worker" ]]; then
    SHUFFLE_JAR="${SPARK_HOME}/yarn/spark-${SPARK_VERSION}-yarn-shuffle.jar"
    if [[ ! -f "${SHUFFLE_JAR}" ]]; then
        echo "[오류] 셔플 JAR를 찾을 수 없습니다: ${SHUFFLE_JAR}"
        exit 1
    fi
    rm -f "${HADOOP_HOME}/share/hadoop/yarn/lib"/spark-*-yarn-shuffle.jar
    install -m 0644 -o hadoop -g hadoop "${SHUFFLE_JAR}" "${HADOOP_HOME}/share/hadoop/yarn/lib/"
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

SPARK_HISTORY_HOST="${SPARK_HISTORY_HOST:-${HADOOP_MASTER_HOST}}"
SPARK_HISTORY_PORT="${SPARK_HISTORY_PORT:-18080}"
SPARK_DRIVER_MEMORY="${SPARK_DRIVER_MEMORY:-512m}"
SPARK_EXECUTOR_MEMORY="${SPARK_EXECUTOR_MEMORY:-512m}"
SPARK_EXECUTOR_CORES="${SPARK_EXECUTOR_CORES:-1}"
SPARK_MAX_EXECUTORS="${SPARK_MAX_EXECUTORS:-2}"
SPARK_DAEMON_MEMORY="${SPARK_DAEMON_MEMORY:-384m}"

echo "============================================================"
echo "  [역할: spark-${ROLE}] Apache Spark ${SPARK_VERSION}"
echo "  HDFS=${HDFS_BASE_URI} | HISTORY=${SPARK_HISTORY_HOST}:${SPARK_HISTORY_PORT}"
echo "============================================================"

# 4. spark-defaults.conf 작성 (공통)
echo "[4/5] spark-defaults.conf 작성..."
DRIVER_HOST_LINE=""
if [[ "${ROLE}" == "gateway" ]]; then
    if [[ -z "${VM_IP:-}" ]]; then
        DEFAULT_IF="$(ip -4 route show default | awk 'NR == 1 {for (i=1; i<NF; i++) if ($i == "dev") print $(i+1)}')"
        for IFACE in "${DEFAULT_IF}" ens33; do
            [[ -n "${IFACE}" ]] || continue
            VM_IP="$(ip -4 -o addr show dev "${IFACE}" scope global | awk 'NR == 1 {print $4}' | cut -d/ -f1)" || continue
            [[ -z "${VM_IP}" ]] || break
        done
    fi
    if [[ -n "${VM_IP:-}" ]]; then
        DRIVER_HOST_LINE="spark.driver.host                     ${VM_IP}"
    fi
fi
# Hive 클라이언트가 추가한 Spark SQL 설정 유지
SQL_DEFAULTS=""
if [[ -f "${SPARK_HOME}/conf/spark-defaults.conf" ]]; then
    SQL_DEFAULTS="$(grep -E '^[[:space:]]*spark\.sql\.' "${SPARK_HOME}/conf/spark-defaults.conf" || true)"
fi
cat <<EOF > "${SPARK_HOME}/conf/spark-defaults.conf"
spark.master                          yarn
${DRIVER_HOST_LINE}
spark.driver.memory                   ${SPARK_DRIVER_MEMORY}
spark.executor.memory                 ${SPARK_EXECUTOR_MEMORY}
spark.executor.cores                  ${SPARK_EXECUTOR_CORES}
spark.shuffle.service.enabled         true
spark.dynamicAllocation.enabled       true
spark.dynamicAllocation.maxExecutors  ${SPARK_MAX_EXECUTORS}
spark.yarn.archive                    ${HDFS_BASE_URI}/apps/spark-jars.zip
spark.eventLog.enabled                true
spark.eventLog.dir                    ${HDFS_BASE_URI}/spark-events
spark.history.fs.logDirectory         ${HDFS_BASE_URI}/spark-events
spark.history.ui.port                 ${SPARK_HISTORY_PORT}
spark.yarn.historyServer.address      ${SPARK_HISTORY_HOST}:${SPARK_HISTORY_PORT}
EOF
if [[ -n "${SQL_DEFAULTS}" ]]; then
    printf '%s\n' "${SQL_DEFAULTS}" >> "${SPARK_HOME}/conf/spark-defaults.conf"
fi
chown hadoop:hadoop "${SPARK_HOME}/conf/spark-defaults.conf"

# 5. 역할별 마무리
if [[ "${ROLE}" == "worker" ]]; then
    echo "[5/5] 워커 YARN 외부 셔플 서비스(:7337) 구성 및 NodeManager 재기동..."

    python3 - "${HADOOP_CONF_DIR}/yarn-site.xml" <<'PY'
import sys, xml.etree.ElementTree as ET

path = sys.argv[1]
tree = ET.parse(path)
root = tree.getroot()

def get_prop(name):
    for p in root.findall("property"):
        if p.findtext("name", "").strip() == name:
            return p
    return None

def set_prop(name, value):
    p = get_prop(name)
    if p is None:
        p = ET.SubElement(root, "property")
        n = ET.SubElement(p, "name")
        v = ET.SubElement(p, "value")
        n.text = name
        v.text = value
    else:
        v = p.find("value")
        if v is None:
            v = ET.SubElement(p, "value")
        v.text = value

aux = get_prop("yarn.nodemanager.aux-services")
aux_vals = [x.strip() for x in (aux.findtext("value", "") if aux is not None else "").split(",") if x.strip()]
if "spark_shuffle" not in aux_vals:
    aux_vals.append("spark_shuffle")
set_prop("yarn.nodemanager.aux-services", ",".join(aux_vals))
set_prop("yarn.nodemanager.aux-services.spark_shuffle.class", "org.apache.spark.network.yarn.YarnShuffleService")
set_prop("yarn.nodemanager.vmem-check-enabled", "false")

ET.indent(tree, space="    ")
tree.write(path, encoding="utf-8", xml_declaration=True)
PY
    chown hadoop:hadoop "${HADOOP_CONF_DIR}/yarn-site.xml"

    su - hadoop -c "source /etc/profile.d/hadoop.sh && \
        (pgrep -f '[p]roc_nodemanager' >/dev/null && yarn --daemon stop nodemanager || true) && \
        yarn --daemon start nodemanager </dev/null >/dev/null 2>&1"

    READY=false
    for (( i=0; i<20; i++ )); do
        if ss -ltn | grep -q ':7337 '; then
            READY=true
            break
        fi
        sleep 1
    done
    if [[ "${READY}" != "true" ]]; then
        echo "[오류] Spark 셔플 서비스 포트(7337)가 열리지 않았습니다. /opt/hadoop/logs/*nodemanager* 로그를 확인하세요."
        exit 1
    fi

    echo ""
    echo "Spark 워커(외부 셔플 서비스) 설정 완료!"
    echo "  - 셔플 JAR : ${HADOOP_HOME}/share/hadoop/yarn/lib/spark-${SPARK_VERSION}-yarn-shuffle.jar"
    echo "  - 셔플 포트 : 7337 (LISTEN 확인)"

elif [[ "${ROLE}" == "history" ]]; then
    echo "[5/5] HDFS /spark-events 준비 및 spark-history.service(:${SPARK_HISTORY_PORT}) 등록..."
    su - hadoop -c "source /etc/profile.d/hadoop.sh && \
        hdfs dfs -mkdir -p /spark-events && \
        hdfs dfs -chmod 1777 /spark-events"

    cat <<EOF > /etc/systemd/system/spark-history.service
[Unit]
Description=Apache Spark History Server
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=hadoop
Group=hadoop
Environment=JAVA_HOME=${JAVA_HOME_DIR}
Environment=HADOOP_HOME=${HADOOP_HOME}
Environment=HADOOP_CONF_DIR=${HADOOP_CONF_DIR}
Environment=SPARK_HOME=${SPARK_HOME}
Environment=SPARK_DAEMON_MEMORY=${SPARK_DAEMON_MEMORY}
Environment=SPARK_NO_DAEMONIZE=true
ExecStart=${SPARK_HOME}/sbin/start-history-server.sh
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    systemctl enable spark-history
    systemctl restart spark-history

    READY=false
    for (( i=0; i<30; i++ )); do
        if ss -ltn | grep -q ":${SPARK_HISTORY_PORT} "; then
            READY=true
            break
        fi
        sleep 1
    done
    if [[ "${READY}" != "true" ]]; then
        echo "[오류] Spark History Server(:${SPARK_HISTORY_PORT})가 기동되지 않았습니다. journalctl -u spark-history를 확인하세요."
        exit 1
    fi

    echo ""
    echo "Spark History Server 설치 완료!"
    echo "  - 상태   : $(systemctl is-active spark-history)"
    echo "  - Web UI : http://${SPARK_HISTORY_HOST}:${SPARK_HISTORY_PORT}"

else
    echo "[5/5] Spark JAR 아카이브 패키징 및 HDFS(/apps/spark-jars.zip) 업로드..."
    su - hadoop -c "source /etc/profile.d/hadoop.sh && \
        hdfs dfs -mkdir -p /apps /spark-events && \
        hdfs dfs -chmod 1777 /spark-events"

    if [[ "${SPARK_FORCE_ARCHIVE:-false}" == "true" ]] || ! su - hadoop -c "source /etc/profile.d/hadoop.sh && hdfs dfs -test -e /apps/spark-jars.zip"; then
        ARCHIVE_TMP="$(mktemp -u /tmp/spark-jars-XXXXXX.zip)"
        (cd "${SPARK_HOME}/jars" && zip -q -r "${ARCHIVE_TMP}" .)
        chown hadoop:hadoop "${ARCHIVE_TMP}"
        su - hadoop -c "source /etc/profile.d/hadoop.sh && hdfs dfs -put -f '${ARCHIVE_TMP}' /apps/spark-jars.zip"
        rm -f "${ARCHIVE_TMP}"
    else
        echo "  - HDFS /apps/spark-jars.zip이 이미 존재해 업로드를 건너뜁니다(강제 갱신: SPARK_FORCE_ARCHIVE=true)."
    fi
    su - hadoop -c "source /etc/profile.d/hadoop.sh && hdfs dfs -ls -h /apps/spark-jars.zip"

    echo ""
    echo "Spark 게이트웨이 클라이언트 설치 완료!"
    echo "  - Spark 버전    : ${SPARK_VERSION}"
    if compgen -G "${SPARK_HOME}/jars/spark-sql-kafka-0-10_*.jar" >/dev/null; then
        echo "  - Kafka 커넥터  : JAR 있음"
    else
        echo "  - Kafka 커넥터  : JAR 없음"
    fi
    echo "  - YARN 아카이브 : ${HDFS_BASE_URI}/apps/spark-jars.zip"
    echo "  - History UI    : http://${SPARK_HISTORY_HOST}:${SPARK_HISTORY_PORT}"
    echo "  - 테스트 실행   : su - hadoop -c \"spark-submit --class org.apache.spark.examples.SparkPi ${SPARK_HOME}/examples/jars/spark-examples_*.jar 10\""
fi
