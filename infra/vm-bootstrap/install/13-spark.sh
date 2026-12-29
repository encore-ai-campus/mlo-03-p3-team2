#!/usr/bin/env bash
# 역할: Apache Spark 4.1.4 설치 (YARN 연동 — gateway / history / worker 셔플 서비스)
# 사전 조건: 12-hadoop.sh로 Hadoop(HDFS/YARN)이 설치되어 있어야 합니다.
# 사용법:
#   sudo bash 13-spark.sh gateway   # gw-01: Spark 클라이언트 + spark-defaults.conf + HDFS spark-jars.zip 업로드
#   sudo bash 13-spark.sh history   # master-01: Spark History Server (systemd, :18080)
#   sudo bash 13-spark.sh worker    # worker-01/02: YARN 외부 셔플 서비스 JAR 배치 + yarn-site.xml 반영 + NM 재기동 (:7337)
#
# 주요 환경변수:
#   SPARK_ROLE            : gateway | history | worker (기본: $1 또는 gateway)
#   SPARK_VERSION         : 기본 4.1.4
#   SPARK_INSTALL_KAFKA_CONNECTOR : gateway에 Kafka 커넥터 설치 여부 (기본: true)
#   SPARK_SCALA_VERSION   : Spark용 Scala 바이너리 버전 (기본: 2.13)
#   KAFKA_CLIENTS_VERSION : Kafka 클라이언트 버전 (기본: 3.9.1)
#   COMMONS_POOL2_VERSION : Commons Pool2 버전 (기본: 2.12.1)
#   MAVEN_REPO_URL        : Maven 저장소 주소 (기본: https://repo1.maven.org/maven2)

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
