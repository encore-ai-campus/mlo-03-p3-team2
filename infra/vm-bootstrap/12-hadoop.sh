#!/usr/bin/env bash
# 역할: Apache Hadoop 3.4.3 단일 마스터 + 워커 증설형 클러스터 설치 (.txt 기준 디폴트)
# 사용법:
#   sudo bash 12-hadoop.sh master
#   sudo bash 12-hadoop.sh worker
#   sudo bash 12-hadoop.sh gateway
#   sudo bash 12-hadoop.sh add-worker <워커_호스트명> <워커_IP>
#
# 주요 환경변수 (미지정 시 .txt 기본값 적용):
#   HADOOP_ROLE          : master | worker | gateway | add-worker (기본: $1 또는 master)
#   HADOOP_VERSION       : 기본 3.4.3 (필요 시 3.5.0 등으로 변경 가능)
#   HADOOP_MASTER_HOST   : 마스터 호스트명 (master 모드 기본: 현재 호스트명, worker 모드 필수 또는 기본 master-01)
#   HADOOP_MASTER_IP     : 마스터 IP (master 모드 기본: 자동 감지 VM_IP, worker 모드 필수)
#   HADOOP_MASTER_PUBKEY : 마스터 hadoop 계정의 SSH 공개키 (worker 모드에서 비밀번호 없는 SSH 자동 등록)
#   HADOOP_HOSTS         : 추가 /etc/hosts 매핑 (예: "worker-01:192.168.0.183", 워커 추가 시 쉼표로 확장)
#   HADOOP_WORKERS       : 마스터 workers 파일에 등록할 워커 호스트명 목록 (예: "worker-01", 필요 시 쉼표로 확장)
#   HADOOP_USER_PASSWORD : (선택) hadoop 계정 비밀번호 설정 시 지정
#   HADOOP_AUTO_START    : master 모드 설치 후 데몬 자동 기동 여부 (기본: true)
#   HDFS_RPC_PORT          : 기본 9000 (.pptx 기준 8020 변경 가능)
#   HDFS_HTTP_PORT         : 기본 9870
#   HADOOP_HTTP_STATICUSER : 기본 hadoop (Web UI 정적 사용자)
#   HDFS_REPLICATION     : 기본 2
#   HDFS_BLOCKSIZE       : 기본 67108864 (64MB)
#   YARN_NM_MEMORY_MB    : 기본 3072
#   YARN_MIN_ALLOC_MB    : 기본 512
#   YARN_MAX_ALLOC_MB    : 기본 3072
#   YARN_NM_VCORES       : 기본 2
#   YARN_AM_MAX_PERCENT  : 기본 0.5 (capacity-scheduler.xml AM 최대 비율)

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

ROLE="${1:-${HADOOP_ROLE:-master}}"
case "${ROLE}" in
    master|worker|gateway|add-worker) ;;
    *)
        echo "사용법: bash $0 [master|worker|gateway|add-worker <워커_호스트명> <워커_IP>]"
        exit 1
        ;;
esac

JAVA_HOME_DIR="/usr/lib/jvm/java-17-openjdk-amd64"
HADOOP_HOME="/opt/hadoop"
HADOOP_CONF_DIR="${HADOOP_HOME}/etc/hadoop"
HADOOP_DATA_DIR="${HADOOP_DATA_DIR:-/data/hadoop}"
HADOOP_VERSION="${HADOOP_VERSION:-3.4.3}"
HADOOP_TGZ_URL="${HADOOP_TGZ_URL:-https://downloads.apache.org/hadoop/common/hadoop-${HADOOP_VERSION}/hadoop-${HADOOP_VERSION}.tar.gz}"
HADOOP_FALLBACK_URL="https://archive.apache.org/dist/hadoop/common/hadoop-${HADOOP_VERSION}/hadoop-${HADOOP_VERSION}.tar.gz"

HDFS_RPC_PORT="${HDFS_RPC_PORT:-9000}"
HDFS_HTTP_PORT="${HDFS_HTTP_PORT:-9870}"
HADOOP_HTTP_STATICUSER="${HADOOP_HTTP_STATICUSER:-hadoop}"
HDFS_REPLICATION="${HDFS_REPLICATION:-2}"
HDFS_BLOCKSIZE="${HDFS_BLOCKSIZE:-67108864}"
YARN_NM_MEMORY_MB="${YARN_NM_MEMORY_MB:-3072}"
YARN_MIN_ALLOC_MB="${YARN_MIN_ALLOC_MB:-512}"
YARN_MAX_ALLOC_MB="${YARN_MAX_ALLOC_MB:-3072}"
YARN_NM_VCORES="${YARN_NM_VCORES:-2}"
YARN_AM_MAX_PERCENT="${YARN_AM_MAX_PERCENT:-0.5}"
HADOOP_AUTO_START="${HADOOP_AUTO_START:-true}"

HOSTS_BEGIN="# BEGIN ENSHORA HADOOP HOSTS"
HOSTS_END="# END ENSHORA HADOOP HOSTS"

detect_vm_ip() {
    if [[ -n "${VM_IP:-}" ]]; then
        printf '%s\n' "${VM_IP}"
        return 0
    fi
    local default_if iface ip_addr
    default_if="$(ip -4 route show default | awk 'NR == 1 {for (i=1; i<NF; i++) if ($i == "dev") print $(i+1)}')"
    for iface in "${default_if}" ens33; do
        [[ -n "${iface}" ]] || continue
        ip_addr="$(ip -4 -o addr show dev "${iface}" scope global | awk 'NR == 1 {print $4}' | cut -d/ -f1)" || continue
        if [[ -n "${ip_addr}" ]]; then
            printf '%s\n' "${ip_addr}"
            return 0
        fi
    done
    return 1
}

upsert_hosts_entry() {
    local host="$1"
    local ip="$2"
    local tmp_hosts
    tmp_hosts="$(mktemp)"

    if ! grep -Fqx "${HOSTS_BEGIN}" /etc/hosts; then
        printf '\n%s\n%s\n' "${HOSTS_BEGIN}" "${HOSTS_END}" >> /etc/hosts
    fi

    awk -v begin="${HOSTS_BEGIN}" -v end="${HOSTS_END}" -v host="${host}" -v ip="${ip}" '
        $0 == begin { in_block = 1; print; next }
        $0 == end {
            if (!updated) {
                printf "%s\t%s\n", ip, host
                updated = 1
            }
            in_block = 0
            print
            next
        }
        in_block {
            if ($2 == host) {
                if (!updated) {
                    printf "%s\t%s\n", ip, host
                    updated = 1
                }
                next
            }
        }
        { print }
    ' /etc/hosts > "${tmp_hosts}"
    cat "${tmp_hosts}" > /etc/hosts
    rm -f "${tmp_hosts}"
}

remove_loopback_hostname() {
    local host="$1"
    # Ubuntu 기본 127.0.1.1 <hostname> 이 있으면 NameNode가 루프백에만 바인딩되므로 제거
    if grep -Eq "^127\.0\.1\.1[[:space:]]+${host}([[:space:]]|$)" /etc/hosts; then
        sed -i -E "s#^127\.0\.1\.1[[:space:]]+${host}([[:space:]]|\$).*#127.0.1.1\tlocalhost#" /etc/hosts
    fi
}

add_worker_to_file() {
    local worker_host="$1"
    local workers_file="${HADOOP_CONF_DIR}/workers"
    touch "${workers_file}"
    if ! grep -Fqx "${worker_host}" "${workers_file}"; then
        printf '%s\n' "${worker_host}" >> "${workers_file}"
    fi
    chown hadoop:hadoop "${workers_file}"
}

# ==============================================================================
# add-worker 모드: 실행 중인 마스터에 새 워커 노드를 등록하고 설정 동기화 + 워커 데몬 기동
# ==============================================================================
if [[ "${ROLE}" == "add-worker" ]]; then
    if [[ "$#" -lt 3 ]]; then
        echo "사용법: sudo bash $0 add-worker <워커_호스트명> <워커_IP>"
        exit 1
    fi
    NEW_WORKER_HOST="$2"
    NEW_WORKER_IP="$3"

    if [[ ! "${NEW_WORKER_HOST}" =~ ^[a-zA-Z0-9][a-zA-Z0-9-]{0,62}$ ]]; then
        echo "[오류] 올바른 호스트명이 아닙니다: ${NEW_WORKER_HOST}"
        exit 1
    fi
    if [[ ! "${NEW_WORKER_IP}" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
        echo "[오류] 올바른 IPv4 주소가 아닙니다: ${NEW_WORKER_IP}"
        exit 1
    fi
    if [[ ! -d "${HADOOP_CONF_DIR}" ]]; then
        echo "[오류] 마스터에 Hadoop(${HADOOP_HOME})이 먼저 설치되어 있어야 합니다."
        exit 1
    fi

    echo "============================================================"
    echo "  [Hadoop 워커 증설] ${NEW_WORKER_HOST} (${NEW_WORKER_IP})"
    echo "============================================================"

    echo "[1/4] 마스터 /etc/hosts 및 workers 파일 등록..."
    upsert_hosts_entry "${NEW_WORKER_HOST}" "${NEW_WORKER_IP}"
    add_worker_to_file "${NEW_WORKER_HOST}"

    echo "[2/4] 마스터 -> 워커 비밀번호 없는 SSH 접속 확인..."
    if ! su - hadoop -c "ssh -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=accept-new hadoop@${NEW_WORKER_HOST} true"; then
        echo "[오류] hadoop@${NEW_WORKER_HOST} 비밀번호 없는 SSH 접속에 실패했습니다."
        echo "  워커 부트스트랩 시 HADOOP_MASTER_PUBKEY를 전달했는지 확인하거나 아래 명령으로 키를 복사하세요:"
        echo "  su - hadoop -c \"ssh-copy-id hadoop@${NEW_WORKER_HOST}\""
        exit 1
    fi

    echo "[3/4] Hadoop 설정 파일 동기화 (${HADOOP_CONF_DIR} -> ${NEW_WORKER_HOST})..."
    su - hadoop -c "scp -q -r ${HADOOP_CONF_DIR}/* hadoop@${NEW_WORKER_HOST}:${HADOOP_CONF_DIR}/"

    echo "[4/4] 워커 데몬(DataNode, NodeManager) 기동..."
    su - hadoop -c "ssh hadoop@${NEW_WORKER_HOST} 'source /etc/profile.d/hadoop.sh && \
        (pgrep -f \"[p]roc_datanode\" >/dev/null || hdfs --daemon start datanode) && \
        (pgrep -f \"[p]roc_nodemanager\" >/dev/null || yarn --daemon start nodemanager) && \
        sleep 2 && jps'"

    echo ""
    echo "워커 증설 완료: ${NEW_WORKER_HOST} (${NEW_WORKER_IP})"
    echo "  - 등록된 workers 목록:"
    sed 's/^/    /' "${HADOOP_CONF_DIR}/workers"
    exit 0
fi

# 1. Java 17 및 필수 패키지 설치
echo "[1/7] openjdk-17-jdk 및 필수 패키지 설치..."
if [[ ! -d "${JAVA_HOME_DIR}" ]] || ! command -v wget >/dev/null || ! command -v rsync >/dev/null || ! command -v sshd >/dev/null; then
    apt-get -o DPkg::Lock::Timeout=120 update
    apt-get -o DPkg::Lock::Timeout=120 install -y openjdk-17-jdk openssh-server openssh-client wget rsync
fi

if [[ ! -d "${JAVA_HOME_DIR}" ]]; then
    echo "[오류] JAVA_HOME(${JAVA_HOME_DIR})을 찾을 수 없습니다."
    exit 1
fi

# hadoop 사용자 생성
if ! id -u hadoop >/dev/null 2>&1; then
    useradd -m -s /bin/bash hadoop
fi
chown hadoop:hadoop /home/hadoop && chmod 750 /home/hadoop

# 2. Hadoop 다운로드 및 설치 (/opt/hadoop)
echo "[2/7] Apache Hadoop ${HADOOP_VERSION} 설치 확인..."
if [[ ! -x "${HADOOP_HOME}/bin/hdfs" ]] || [[ ! -f "${HADOOP_HOME}/share/hadoop/common/hadoop-common-${HADOOP_VERSION}.jar" ]]; then
    TMP_DIR="$(mktemp -d)"
    trap 'rm -rf "${TMP_DIR}"' EXIT
    if ! wget --timeout=15 --tries=2 -qO "${TMP_DIR}/hadoop.tar.gz" "${HADOOP_TGZ_URL}"; then
        echo "  - 공식 다운로드 서버 실패 — Apache 보관 서버에서 다시 다운로드합니다..."
        wget --timeout=30 --tries=2 -qO "${TMP_DIR}/hadoop.tar.gz" "${HADOOP_FALLBACK_URL}"
    fi
    tar -xzf "${TMP_DIR}/hadoop.tar.gz" -C "${TMP_DIR}"
    EXTRACTED_DIR="${TMP_DIR}/hadoop-${HADOOP_VERSION}"
    [[ -x "${EXTRACTED_DIR}/bin/hdfs" ]]
    if [[ -d "${HADOOP_HOME}" ]]; then
        mv "${HADOOP_HOME}" "${HADOOP_HOME}.bak.$(date +%Y%m%d%H%M%S)"
    fi
    mv "${EXTRACTED_DIR}" "${HADOOP_HOME}"
fi
chown -R hadoop:hadoop "${HADOOP_HOME}"

# 3. 환경변수 설정 (/etc/profile.d/hadoop.sh 및 /home/hadoop/.bashrc)
echo "[3/7] 환경변수 설정 (/etc/profile.d/hadoop.sh)..."
cat <<EOF > /etc/profile.d/hadoop.sh
export JAVA_HOME=${JAVA_HOME_DIR}
export HADOOP_HOME=${HADOOP_HOME}
export HADOOP_INSTALL=\$HADOOP_HOME
export HADOOP_CONF_DIR=\$HADOOP_HOME/etc/hadoop
export HADOOP_COMMON_HOME=\$HADOOP_HOME
export HADOOP_HDFS_HOME=\$HADOOP_HOME
export HADOOP_YARN_HOME=\$HADOOP_HOME
export HADOOP_MAPRED_HOME=\$HADOOP_HOME
export PATH=\$PATH:\$HADOOP_HOME/bin:\$HADOOP_HOME/sbin
EOF
chmod 0644 /etc/profile.d/hadoop.sh

BASHRC_LINE='[ -f /etc/profile.d/hadoop.sh ] && . /etc/profile.d/hadoop.sh'
if ! grep -Fqx "${BASHRC_LINE}" /home/hadoop/.bashrc; then
    printf '\n%s\n' "${BASHRC_LINE}" >> /home/hadoop/.bashrc
    chown hadoop:hadoop /home/hadoop/.bashrc
fi

# 데이터 디렉터리 준비
if [[ "${ROLE}" == "master" ]]; then
    mkdir -p "${HADOOP_DATA_DIR}/namenode" "${HADOOP_DATA_DIR}/tmp"
elif [[ "${ROLE}" == "worker" ]]; then
    mkdir -p "${HADOOP_DATA_DIR}/datanode" "${HADOOP_DATA_DIR}/tmp"
else
    mkdir -p "${HADOOP_DATA_DIR}/tmp"
fi
chown -R hadoop:hadoop "${HADOOP_DATA_DIR}"

# ==============================================================================
# master / worker 공통 변수 결정
# ==============================================================================
VM_IP="$(detect_vm_ip || true)"
if [[ -z "${VM_IP}" ]]; then
    echo "[오류] IP 주소를 감지할 수 없습니다. VM_IP를 지정해 주세요."
    exit 1
fi
VM_HOSTNAME="${VM_HOSTNAME:-$(hostname -s)}"

if [[ "${ROLE}" == "master" ]]; then
    HADOOP_MASTER_HOST="${HADOOP_MASTER_HOST:-${VM_HOSTNAME}}"
    HADOOP_MASTER_IP="${HADOOP_MASTER_IP:-${VM_IP}}"
else
    HADOOP_MASTER_HOST="${HADOOP_MASTER_HOST:-master-01}"
    if [[ -z "${HADOOP_MASTER_IP:-}" ]]; then
        echo "[오류] ${ROLE} 모드에서는 HADOOP_MASTER_IP를 반드시 지정해야 합니다."
        exit 1
    fi
fi

echo "============================================================"
echo "  [역할: hadoop-${ROLE}] Apache Hadoop ${HADOOP_VERSION}"
echo "  NODE=${VM_HOSTNAME} (${VM_IP}) | MASTER=${HADOOP_MASTER_HOST} (${HADOOP_MASTER_IP})"
echo "  HDFS=hdfs://${HADOOP_MASTER_HOST}:${HDFS_RPC_PORT} | REP=${HDFS_REPLICATION}"
echo "============================================================"

# 4. /etc/hosts 설정
echo "[4/7] /etc/hosts 설정..."
remove_loopback_hostname "${VM_HOSTNAME}"
upsert_hosts_entry "${HADOOP_MASTER_HOST}" "${HADOOP_MASTER_IP}"
if [[ "${VM_HOSTNAME}" != "${HADOOP_MASTER_HOST}" ]]; then
    upsert_hosts_entry "${VM_HOSTNAME}" "${VM_IP}"
fi

if [[ -n "${HADOOP_HOSTS:-}" ]]; then
    IFS=',' read -ra HOST_ENTRIES <<< "${HADOOP_HOSTS}"
    for entry in "${HOST_ENTRIES[@]}"; do
        entry="${entry//[[:space:]]/}"
        [[ -n "${entry}" ]] || continue
        entry_host="${entry%%[:=]*}"
        entry_ip="${entry#*[:=]}"
        if [[ -n "${entry_host}" && "${entry_ip}" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
            upsert_hosts_entry "${entry_host}" "${entry_ip}"
        else
            echo "  [경고] HADOOP_HOSTS 항목 형식을 무시합니다(형식: 호스트명:IP): ${entry}"
        fi
    done
fi

systemctl enable --now ssh

# 5. hadoop 계정 및 SSH 설정
echo "[5/7] hadoop 계정 및 SSH 설정..."
if [[ -n "${HADOOP_USER_PASSWORD:-}" ]]; then
    printf 'hadoop:%s\n' "${HADOOP_USER_PASSWORD}" | chpasswd
else
    # 비밀번호 미지정 시에도 SSH 공개키 로그인이 차단되지 않도록 계정을 잠금 해제('*') 상태로 유지
    if passwd -S hadoop 2>/dev/null | awk '{print $2}' | grep -qx 'L'; then
        usermod -p '*' hadoop
    fi
fi

install -d -m 0700 -o hadoop -g hadoop /home/hadoop/.ssh
touch /home/hadoop/.ssh/authorized_keys
chmod 0600 /home/hadoop/.ssh/authorized_keys
chown hadoop:hadoop /home/hadoop/.ssh/authorized_keys

cat <<'EOF' > /home/hadoop/.ssh/config
Host *
    StrictHostKeyChecking accept-new
    ServerAliveInterval 60
EOF
chmod 0600 /home/hadoop/.ssh/config
chown hadoop:hadoop /home/hadoop/.ssh/config

if [[ "${ROLE}" == "master" ]]; then
    if [[ ! -f /home/hadoop/.ssh/id_ed25519 ]]; then
        su - hadoop -c "ssh-keygen -t ed25519 -N '' -f /home/hadoop/.ssh/id_ed25519 -C 'hadoop@${VM_HOSTNAME}'" >/dev/null
    fi
    MASTER_PUBKEY="$(cat /home/hadoop/.ssh/id_ed25519.pub)"
    if ! grep -Fqx "${MASTER_PUBKEY}" /home/hadoop/.ssh/authorized_keys; then
        printf '%s\n' "${MASTER_PUBKEY}" >> /home/hadoop/.ssh/authorized_keys
    fi
elif [[ "${ROLE}" == "worker" ]]; then
    if [[ -n "${HADOOP_MASTER_PUBKEY:-}" ]]; then
        if ! grep -Fqx "${HADOOP_MASTER_PUBKEY}" /home/hadoop/.ssh/authorized_keys; then
            printf '%s\n' "${HADOOP_MASTER_PUBKEY}" >> /home/hadoop/.ssh/authorized_keys
        fi
        echo "  - 마스터 SSH 공개키를 /home/hadoop/.ssh/authorized_keys에 등록했습니다."
    else
        echo "  [안내] HADOOP_MASTER_PUBKEY가 지정되지 않았습니다. 마스터에서 ssh-copy-id hadoop@${VM_HOSTNAME}를 실행해 주세요."
    fi
else
    # gateway 모드: 선택적으로 HADOOP_MASTER_PUBKEY 등록 (데몬 미기동 클라이언트 전용)
    if [[ -n "${HADOOP_MASTER_PUBKEY:-}" ]]; then
        if ! grep -Fqx "${HADOOP_MASTER_PUBKEY}" /home/hadoop/.ssh/authorized_keys; then
            printf '%s\n' "${HADOOP_MASTER_PUBKEY}" >> /home/hadoop/.ssh/authorized_keys
        fi
    fi
fi

echo "[6/7] Hadoop 설정 파일 구성..."

# hadoop-env.sh
ENV_BEGIN="# BEGIN ENSHORA HADOOP ENV"
ENV_END="# END ENSHORA HADOOP ENV"
if grep -Fqx "${ENV_BEGIN}" "${HADOOP_CONF_DIR}/hadoop-env.sh"; then
    sed -i "/^${ENV_BEGIN}$/,/^${ENV_END}$/d" "${HADOOP_CONF_DIR}/hadoop-env.sh"
fi
cat <<EOF >> "${HADOOP_CONF_DIR}/hadoop-env.sh"
${ENV_BEGIN}
export JAVA_HOME=${JAVA_HOME_DIR}
export HADOOP_HOME=${HADOOP_HOME}
export HADOOP_CONF_DIR=\$HADOOP_HOME/etc/hadoop
${ENV_END}
EOF

# core-site.xml
cat <<EOF > "${HADOOP_CONF_DIR}/core-site.xml"
<?xml version="1.0" encoding="UTF-8"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
    <property>
        <name>fs.defaultFS</name>
        <value>hdfs://${HADOOP_MASTER_HOST}:${HDFS_RPC_PORT}</value>
    </property>
    <property>
        <name>hadoop.tmp.dir</name>
        <value>${HADOOP_DATA_DIR}/tmp</value>
    </property>
    <property>
        <name>hadoop.http.staticuser.user</name>
        <value>${HADOOP_HTTP_STATICUSER}</value>
    </property>
</configuration>
EOF

# hdfs-site.xml
cat <<EOF > "${HADOOP_CONF_DIR}/hdfs-site.xml"
<?xml version="1.0" encoding="UTF-8"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
    <property>
        <name>dfs.replication</name>
        <value>${HDFS_REPLICATION}</value>
    </property>
    <property>
        <name>dfs.blocksize</name>
        <value>${HDFS_BLOCKSIZE}</value>
    </property>
    <property>
        <name>dfs.namenode.name.dir</name>
        <value>file://${HADOOP_DATA_DIR}/namenode</value>
    </property>
    <property>
        <name>dfs.datanode.data.dir</name>
        <value>file://${HADOOP_DATA_DIR}/datanode</value>
    </property>
    <property>
        <name>dfs.namenode.http-address</name>
        <value>${HADOOP_MASTER_HOST}:${HDFS_HTTP_PORT}</value>
    </property>
</configuration>
EOF

# Spark 워커의 셔플 서비스 설정은 Hadoop 재설정 후에도 유지
AUX_SERVICES=mapreduce_shuffle
SHUFFLE_PROPERTIES=""
if [[ "${ROLE}" == "worker" ]] && grep -q 'spark_shuffle' "${HADOOP_CONF_DIR}/yarn-site.xml"; then
    AUX_SERVICES+=,spark_shuffle
    SHUFFLE_PROPERTIES='    <property>
        <name>yarn.nodemanager.aux-services.spark_shuffle.class</name>
        <value>org.apache.spark.network.yarn.YarnShuffleService</value>
    </property>
    <property>
        <name>yarn.nodemanager.vmem-check-enabled</name>
        <value>false</value>
    </property>'
fi

# yarn-site.xml
cat <<EOF > "${HADOOP_CONF_DIR}/yarn-site.xml"
<?xml version="1.0"?>
<configuration>
    <property>
        <name>yarn.resourcemanager.hostname</name>
        <value>${HADOOP_MASTER_HOST}</value>
    </property>
    <property>
        <name>yarn.nodemanager.aux-services</name>
        <value>${AUX_SERVICES}</value>
    </property>
${SHUFFLE_PROPERTIES}
    <property>
        <name>yarn.nodemanager.env-whitelist</name>
        <value>JAVA_HOME,HADOOP_COMMON_HOME,HADOOP_HDFS_HOME,HADOOP_CONF_DIR,CLASSPATH_PREPEND_DISTCACHE,HADOOP_YARN_HOME,HADOOP_HOME,HADOOP_MAPRED_HOME,PATH,LANG,TZ</value>
    </property>
    <property>
        <name>yarn.nodemanager.resource.memory-mb</name>
        <value>${YARN_NM_MEMORY_MB}</value>
    </property>
    <property>
        <name>yarn.scheduler.minimum-allocation-mb</name>
        <value>${YARN_MIN_ALLOC_MB}</value>
    </property>
    <property>
        <name>yarn.scheduler.maximum-allocation-mb</name>
        <value>${YARN_MAX_ALLOC_MB}</value>
    </property>
    <property>
        <name>yarn.nodemanager.resource.cpu-vcores</name>
        <value>${YARN_NM_VCORES}</value>
    </property>
</configuration>
EOF

# capacity-scheduler.xml (소규모 클러스터 동시 AM 실행 한도 조정)
if [[ -f "${HADOOP_CONF_DIR}/capacity-scheduler.xml" ]]; then
    python3 - "${HADOOP_CONF_DIR}/capacity-scheduler.xml" "${YARN_AM_MAX_PERCENT}" <<'PY'
import sys, xml.etree.ElementTree as ET
path, val = sys.argv[1], sys.argv[2]
tree = ET.parse(path)
root = tree.getroot()
key = "yarn.scheduler.capacity.maximum-am-resource-percent"
for prop in root.findall("property"):
    n = prop.find("name")
    v = prop.find("value")
    if n is not None and n.text == key and v is not None:
        v.text = val
        break
else:
    prop = ET.SubElement(root, "property")
    ET.SubElement(prop, "name").text = key
    ET.SubElement(prop, "value").text = val
tree.write(path, encoding="utf-8", xml_declaration=True)
PY
fi

# mapred-site.xml
cat <<EOF > "${HADOOP_CONF_DIR}/mapred-site.xml"
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
    <property>
        <name>mapreduce.framework.name</name>
        <value>yarn</value>
    </property>
    <property>
        <name>mapreduce.application.classpath</name>
        <value>\$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/*:\$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/lib/*</value>
    </property>
</configuration>
EOF

# workers 파일 (마스터 전용: 최초 설치 시 빈 파일 생성, 재실행 시 기존 등록 워커 보존)
if [[ "${ROLE}" == "master" ]]; then
    if [[ ! -f "${HADOOP_CONF_DIR}/workers" ]]; then
        : > "${HADOOP_CONF_DIR}/workers"
    fi
    if [[ -n "${HADOOP_WORKERS:-}" ]]; then
        IFS=',' read -ra WORKER_LIST <<< "${HADOOP_WORKERS}"
        for w in "${WORKER_LIST[@]}"; do
            w="${w//[[:space:]]/}"
            [[ -n "${w}" ]] || continue
            if [[ ! "${w}" =~ ^[a-zA-Z0-9][a-zA-Z0-9-]{0,62}$ ]]; then
                echo "[오류] 올바른 워커 호스트명이 아닙니다: ${w}"
                exit 1
            fi
            add_worker_to_file "${w}"
        done
    fi
fi

chown -R hadoop:hadoop "${HADOOP_CONF_DIR}"

# 7. 마스터 초기화 및 기동 / 워커 완료 안내
if [[ "${ROLE}" == "master" ]]; then
    echo "[7/7] NameNode 포맷 및 클러스터 기동..."
    if [[ ! -f "${HADOOP_DATA_DIR}/namenode/current/VERSION" ]]; then
        su - hadoop -c "source /etc/profile.d/hadoop.sh && hdfs namenode -format -nonInteractive"
    else
        echo "  - 기존 NameNode 메타데이터(${HADOOP_DATA_DIR}/namenode/current/VERSION)가 있어 포맷을 건너뜁니다."
    fi

    if [[ "${HADOOP_AUTO_START}" == "true" ]]; then
        ALL_WORKERS_REACHABLE=false
        if [[ -s "${HADOOP_CONF_DIR}/workers" ]]; then
            ALL_WORKERS_REACHABLE=true
            while IFS= read -r w; do
                [[ -n "${w}" ]] || continue
                if ! su - hadoop -c "ssh -o BatchMode=yes -o ConnectTimeout=3 -o StrictHostKeyChecking=accept-new hadoop@${w} true" 2>/dev/null; then
                    ALL_WORKERS_REACHABLE=false
                    echo "  [안내] 워커 ${w}에 아직 SSH 접속할 수 없어 마스터 데몬만 먼저 기동합니다."
                fi
            done < "${HADOOP_CONF_DIR}/workers"
        fi
        if [[ "${ALL_WORKERS_REACHABLE}" == "true" ]]; then
            if pgrep -u hadoop -f '[p]roc_(namenode|secondarynamenode|resourcemanager)' >/dev/null; then
                su - hadoop -c "source /etc/profile.d/hadoop.sh && stop-all.sh"
            fi
            su - hadoop -c "source /etc/profile.d/hadoop.sh && start-all.sh"
        else
            # 실행 중인 마스터 데몬은 새 설정으로 다시 기동
            su - hadoop -c 'source /etc/profile.d/hadoop.sh && set -e
                if pgrep -f "[p]roc_resourcemanager" >/dev/null; then yarn --daemon stop resourcemanager; fi
                if pgrep -f "[p]roc_secondarynamenode" >/dev/null; then hdfs --daemon stop secondarynamenode; fi
                if pgrep -f "[p]roc_namenode" >/dev/null; then hdfs --daemon stop namenode; fi'
            su - hadoop -c "source /etc/profile.d/hadoop.sh && \
                (pgrep -f '[p]roc_namenode' >/dev/null || hdfs --daemon start namenode) && \
                (pgrep -f '[p]roc_secondarynamenode' >/dev/null || hdfs --daemon start secondarynamenode) && \
                (pgrep -f '[p]roc_resourcemanager' >/dev/null || yarn --daemon start resourcemanager)"
        fi
        sleep 2
    fi

    if [[ -f "$0" && "$0" != "/usr/local/sbin/hadoop-cluster-ctl" ]]; then
        install -m 0755 "$0" /usr/local/sbin/hadoop-cluster-ctl
    fi

    echo ""
    echo "Hadoop 마스터(${VM_HOSTNAME}) 설치 완료!"
    echo "  - HDFS NameNode UI     : http://${HADOOP_MASTER_IP}:${HDFS_HTTP_PORT}"
    echo "  - YARN ResourceManager : http://${HADOOP_MASTER_IP}:8088"
    echo "  - 워커 증설 명령       : sudo hadoop-cluster-ctl add-worker <워커_호스트명> <워커_IP>"
    echo "  - 현재 Java 프로세스   :"
    su - hadoop -c "source /etc/profile.d/hadoop.sh && jps" | sed 's/^/    /'
    echo ""
    echo "  [워커 부트스트랩 시 전달할 HADOOP_MASTER_PUBKEY]"
    cat /home/hadoop/.ssh/id_ed25519.pub
elif [[ "${ROLE}" == "worker" ]]; then
    # 이미 합류한 워커만 재기동
    su - hadoop -c 'source /etc/profile.d/hadoop.sh && set -e
        if pgrep -f "[p]roc_datanode" >/dev/null; then
            hdfs --daemon stop datanode && hdfs --daemon start datanode
        fi
        if pgrep -f "[p]roc_nodemanager" >/dev/null; then
            yarn --daemon stop nodemanager && yarn --daemon start nodemanager
        fi'
    echo "[7/7] 워커(${VM_HOSTNAME}) 준비 완료!"
    echo "  - 마스터(${HADOOP_MASTER_HOST})에서 아래 명령으로 이 워커를 클러스터에 합류시키세요:"
    echo "    sudo hadoop-cluster-ctl add-worker ${VM_HOSTNAME} ${VM_IP}"
else
    echo "[7/7] 게이트웨이(${VM_HOSTNAME}) 클라이언트 준비 완료! (데몬 미기동)"
    echo "  - 연결 대상 HDFS : hdfs://${HADOOP_MASTER_HOST}:${HDFS_RPC_PORT}"
    echo "  - 연결 대상 YARN : ${HADOOP_MASTER_HOST}:8032"
    echo "  - 확인 명령      : su - hadoop -c \"hdfs dfs -ls / && yarn node -list\""
fi
