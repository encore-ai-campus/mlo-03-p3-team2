#!/usr/bin/env bash
set -euo pipefail

pipeline_dir="$(cd "$(dirname "$0")/.." && pwd)"
SPARK_SUBMIT="${SPARK_SUBMIT:-/opt/spark/bin/spark-submit}"
YARN_BIN="${YARN_BIN:-/opt/hadoop/bin/yarn}"
SPARK_VERSION="${SPARK_VERSION:-4.1.4}"
SECURITY_TRIGGER_MODE="${SECURITY_TRIGGER_MODE:-available-now}"
case "${1:-}" in
    bronze|security-bronze) stage=bronze ;;
    silver|security-silver) stage=silver ;;
    gold|security-gold) stage=gold ;;
    all)
        bash "$0" bronze && bash "$0" silver && bash "$0" gold
        exit $?
        ;;
    *) echo "사용법: $0 {bronze|silver|gold|all}" >&2; exit 1 ;;
esac
app_tag="enshora-security-${stage}-v1"

# ── 1. 같은 서버의 동시 제출과 YARN 중복 실행 방지
exec 9>"${HOME}/.enshora-security-${stage}.lock"
if ! flock -n 9; then
    echo "보안 ${stage} 제출이 이미 진행 중입니다."
    exit 0
fi
running="$("${YARN_BIN}" application -list \
    -appStates SUBMITTED,ACCEPTED,RUNNING -appTags "${app_tag}")"
if grep -q 'application_[0-9]' <<< "${running}"; then
    echo "이미 실행 중인 YARN 작업이 있습니다 (${app_tag})."
    exit 0
fi

# ── 2. Silver / Gold 배치 제출
if [[ "${stage}" == gold ]]; then
    jdbc_args=()
    if [[ -n "${ADMIN_JDBC_URL:-}" ]]; then
        : "${ADMIN_DB_USER:?Admin DB 사용자 설정이 필요합니다.}"
        : "${HADOOP_CREDENTIAL_PROVIDER_PATH:?Hadoop CredentialProvider 경로가 필요합니다.}"
        if [[ ! -f "${MARIADB_JDBC_JAR:-}" ]]; then
            echo "MariaDB JDBC JAR 파일이 필요합니다." >&2
            exit 1
        fi
        jdbc_jar_name="${MARIADB_JDBC_JAR##*/}"
        jdbc_args=(
            --jars "${MARIADB_JDBC_JAR}"
            --conf "spark.driver.extraClassPath=./${jdbc_jar_name}"
            --conf "spark.executor.extraClassPath=./${jdbc_jar_name}"
            --conf "spark.hadoop.hadoop.security.credential.provider.path=${HADOOP_CREDENTIAL_PROVIDER_PATH}"
            --conf "spark.yarn.appMasterEnv.ADMIN_JDBC_URL=${ADMIN_JDBC_URL}"
            --conf "spark.yarn.appMasterEnv.ADMIN_DB_USER=${ADMIN_DB_USER}"
            --conf "spark.yarn.appMasterEnv.ADMIN_DB_PASSWORD_ALIAS=${ADMIN_DB_PASSWORD_ALIAS:-enshora.admin.db.password}"
        )
    fi
    exec "${SPARK_SUBMIT}" --master yarn --deploy-mode cluster \
        ${jdbc_args[@]+"${jdbc_args[@]}"} \
        --num-executors 1 \
        --conf spark.dynamicAllocation.enabled=false \
        --conf "spark.yarn.tags=${app_tag}" \
        --conf spark.yarn.submit.waitAppCompletion=true \
        --conf "spark.yarn.appMasterEnv.HDFS_SECURITY_SILVER_ROOT=${HDFS_SECURITY_SILVER_ROOT:-/silver/enshora/security}" \
        --conf "spark.yarn.appMasterEnv.HDFS_SECURITY_GOLD_ROOT=${HDFS_SECURITY_GOLD_ROOT:-/gold/enshora/security}" \
        "${pipeline_dir}/gold/security_gold.py"
fi

if [[ "${stage}" == silver ]]; then
    exec "${SPARK_SUBMIT}" --master yarn --deploy-mode cluster \
        --num-executors 1 \
        --conf spark.dynamicAllocation.enabled=false \
        --conf "spark.yarn.tags=${app_tag}" \
        --conf spark.yarn.submit.waitAppCompletion=true \
        --conf "spark.yarn.appMasterEnv.HDFS_SECURITY_BRONZE_ROOT=${HDFS_SECURITY_BRONZE_ROOT:-/bronze/enshora/security}" \
        --conf "spark.yarn.appMasterEnv.HDFS_SECURITY_SILVER_ROOT=${HDFS_SECURITY_SILVER_ROOT:-/silver/enshora/security}" \
        --conf "spark.yarn.appMasterEnv.HAPROXY_IP=${HAPROXY_IP:-192.168.0.164}" \
        "${pipeline_dir}/silver/security_silver.py"
fi

# ── 3. Bronze 공통 토픽 파일 준비
temp_dir="$(mktemp -d)"
trap 'rm -rf "${temp_dir}"' EXIT
zip -q -j "${temp_dir}/topics.zip" "${pipeline_dir}/common/topics.py"

# ── 4. Bronze 제출 (증분 배치만 완료까지 대기)
wait_completion=false
if [[ "${SECURITY_TRIGGER_MODE}" == available-now ]]; then
    wait_completion=true
fi
"${SPARK_SUBMIT}" --master yarn --deploy-mode cluster \
    --packages "org.apache.spark:spark-sql-kafka-0-10_2.13:${SPARK_VERSION}" \
    --py-files "${temp_dir}/topics.zip" \
    --num-executors 1 \
    --conf spark.dynamicAllocation.enabled=false \
    --conf "spark.yarn.tags=${app_tag}" \
    --conf "spark.yarn.submit.waitAppCompletion=${wait_completion}" \
    --conf "spark.yarn.appMasterEnv.KAFKA_BOOTSTRAP_SERVERS=${KAFKA_BOOTSTRAP_SERVERS:-192.168.0.180:9092}" \
    --conf "spark.yarn.appMasterEnv.KAFKA_SECURITY_TOPIC=${KAFKA_SECURITY_TOPIC:-enshora.security.network.v1}" \
    --conf "spark.yarn.appMasterEnv.HDFS_SECURITY_BRONZE_ROOT=${HDFS_SECURITY_BRONZE_ROOT:-/bronze/enshora/security}" \
    --conf "spark.yarn.appMasterEnv.HDFS_CHECKPOINT_ROOT=${HDFS_CHECKPOINT_ROOT:-/checkpoints/enshora}" \
    --conf "spark.yarn.appMasterEnv.KAFKA_STARTING_OFFSETS=${KAFKA_STARTING_OFFSETS:-earliest}" \
    --conf "spark.yarn.appMasterEnv.SECURITY_TRIGGER_MODE=${SECURITY_TRIGGER_MODE}" \
    --conf "spark.yarn.appMasterEnv.SECURITY_PROCESSING_TIME=${SECURITY_PROCESSING_TIME:-1 minute}" \
    "${pipeline_dir}/bronze/security_bronze.py"
