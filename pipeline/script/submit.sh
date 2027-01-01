#!/usr/bin/env bash
# gw-01 Spark gateway에서 사용합니다. 장기 실행 앱의 driver는 YARN에서 실행됩니다.
set -euo pipefail

JOB="${1:-}"
case "${JOB}" in
    bronze-raw|bronze-chat|bronze-search|gold-batch|gold-keywords) ;;
    *)
        echo "사용법: $0 {bronze-raw|bronze-chat|bronze-search|gold-batch|gold-keywords}" >&2
        exit 2
        ;;
esac
if [[ "${JOB}" == bronze-search || "${JOB}" == gold-keywords ]]; then
    search_cutoff="${2:-}"
    if [[ ! "${search_cutoff}" =~ ^[1-9][0-9]{0,9}$ ]] || (( search_cutoff % 1800 != 0 )); then
        echo "검색 작업은 30분 경계의 기준 시각이 필요합니다." >&2
        exit 2
    fi
    search_tag="enshora-search-keywords-${search_cutoff}"
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PIPELINE_DIR="$(dirname -- "${SCRIPT_DIR}")"
SPARK_SUBMIT="${SPARK_SUBMIT:-/opt/spark/bin/spark-submit}"
YARN_BIN="${YARN_BIN:-/opt/hadoop/bin/yarn}"
SPARK_VERSION="${SPARK_VERSION:-4.1.4}"
MARIADB_JDBC_JAR="${MARIADB_JDBC_JAR:-}"
KAFKA_BOOTSTRAP_SERVERS="${KAFKA_BOOTSTRAP_SERVERS:-192.168.0.180:9092}"
HDFS_BRONZE_ROOT="${HDFS_BRONZE_ROOT:-/bronze/enshora}"
HDFS_CHAT_BRONZE_ROOT="${HDFS_CHAT_BRONZE_ROOT:-${HDFS_BRONZE_ROOT}/chat}"
HDFS_SEARCH_BRONZE_ROOT="${HDFS_SEARCH_BRONZE_ROOT:-${HDFS_BRONZE_ROOT}/search-events}"
if [[ "${GOLD_PREVIEW:-0}" == 1 ]]; then
    HDFS_SILVER_ROOT="${HDFS_SILVER_ROOT:-/test/enshora-gold-preview/silver}"
    HDFS_CHAT_GOLD_ROOT="${HDFS_CHAT_GOLD_ROOT:-/test/enshora-gold-preview/gold/chat-daily}"
    HDFS_ANALYTICS_GOLD_ROOT="${HDFS_ANALYTICS_GOLD_ROOT:-/test/enshora-gold-preview/gold/analytics-daily}"
else
    HDFS_SILVER_ROOT="${HDFS_SILVER_ROOT:-/silver/enshora}"
    HDFS_CHAT_GOLD_ROOT="${HDFS_CHAT_GOLD_ROOT:-/gold/enshora/chat-daily}"
    HDFS_ANALYTICS_GOLD_ROOT="${HDFS_ANALYTICS_GOLD_ROOT:-/gold/enshora/analytics-daily}"
fi
HDFS_CHECKPOINT_ROOT="${HDFS_CHECKPOINT_ROOT:-/checkpoints/enshora}"

if [[ ! -x "${SPARK_SUBMIT}" ]]; then
    echo "[오류] spark-submit을 찾을 수 없습니다: ${SPARK_SUBMIT}" >&2
    exit 1
fi

if [[ "${JOB}" == bronze-* || "${JOB}" == gold-keywords ]]; then
    app_tag="enshora-${JOB}-v1"
    exec 9>"${HOME}/.${app_tag}.lock"
    flock -n 9 || exit 1
    running="$("${YARN_BIN}" application -list -appStates SUBMITTED,ACCEPTED,RUNNING -appTags "${app_tag}")"
    grep -q 'Total number of applications' <<<"${running}" || exit 1
    if grep -q 'application_' <<<"${running}"; then
        echo "이미 실행 중인 YARN 작업이 있습니다 (${app_tag})."
        [[ "${JOB}" == bronze-raw || "${JOB}" == bronze-chat ]] && exit 0
        exit 1
    fi
fi

temp_dir="$(mktemp -d)"
trap 'rm -rf -- "${temp_dir}"' EXIT
mkdir -p "${temp_dir}/spark_helpers"
cp "${PIPELINE_DIR}/common/topics.py" "${PIPELINE_DIR}/gold/knu_lexicon.py" "${temp_dir}/spark_helpers/"
if [[ "${JOB}" == gold-batch ]]; then
    cp "${PIPELINE_DIR}/gold/kc_electra.py" \
        "${PIPELINE_DIR}/common/hdfs.py" "${PIPELINE_DIR}/silver/chat_silver.py" "${temp_dir}/spark_helpers/"
fi
(cd "${temp_dir}/spark_helpers" && zip -q -r "${temp_dir}/spark_helpers.zip" .)

packages="org.apache.spark:spark-sql-kafka-0-10_2.13:${SPARK_VERSION}"
jdbc_jar_name="org.mariadb.jdbc_mariadb-java-client-${MARIADB_JDBC_VERSION:-3.5.4}.jar"
if [[ -z "${MARIADB_JDBC_JAR}" ]]; then
    packages+=",org.mariadb.jdbc:mariadb-java-client:${MARIADB_JDBC_VERSION:-3.5.4}"
elif [[ ! -f "${MARIADB_JDBC_JAR}" ]]; then
    echo "[오류] MARIADB_JDBC_JAR 파일이 없습니다: ${MARIADB_JDBC_JAR}" >&2
    exit 1
else
    jdbc_jar_name="$(basename -- "${MARIADB_JDBC_JAR}")"
fi
common=(
    --master yarn
    --deploy-mode cluster
    --packages "${packages}"
    --py-files "${temp_dir}/spark_helpers.zip"
    --conf spark.sql.session.timeZone=Asia/Seoul
)
if [[ -n "${MARIADB_JDBC_JAR}" ]]; then
    common+=(--jars "${MARIADB_JDBC_JAR}")
fi
common+=(--conf "spark.driver.extraClassPath=./${jdbc_jar_name}")
common+=(--conf "spark.executor.extraClassPath=./${jdbc_jar_name}")

case "${JOB}" in
    bronze-raw|bronze-chat|bronze-search)
        mode="${JOB#bronze-}"
        wait_app=false
        if [[ "${JOB}" == bronze-search ]]; then
            app_tag+=",${search_tag}"
            wait_app=true
        fi
        "${SPARK_SUBMIT}" "${common[@]}" \
            --name "Enshora ${JOB}" \
            --conf spark.dynamicAllocation.enabled=false \
            --num-executors 1 \
            --conf "spark.yarn.tags=${app_tag}" \
            --conf "spark.yarn.submit.waitAppCompletion=${wait_app}" \
            "${PIPELINE_DIR}/bronze/bronze_stream.py" \
            --mode "${mode}" \
            --bootstrap-servers "${KAFKA_BOOTSTRAP_SERVERS}" \
            --bronze-root "${HDFS_BRONZE_ROOT}" \
            --chat-root "${HDFS_CHAT_BRONZE_ROOT}" \
            --search-root "${HDFS_SEARCH_BRONZE_ROOT}" \
            --checkpoint-root "${HDFS_CHECKPOINT_ROOT}" \
            --starting-offsets "${KAFKA_STARTING_OFFSETS:-earliest}"
        ;;
    gold-keywords)
        for key in USER_JDBC_URL USER_DB_USER HADOOP_CREDENTIAL_PROVIDER_PATH; do
            if [[ -z "${!key:-}" ]]; then
                echo "[오류] ${key} 설정이 필요합니다." >&2
                exit 1
            fi
        done
        "${SPARK_SUBMIT}" "${common[@]}" \
            --name "Enshora Gold popular keywords" \
            --conf spark.yarn.submit.waitAppCompletion=true \
            --conf "spark.yarn.tags=${app_tag},${search_tag}" \
            --conf "spark.hadoop.hadoop.security.credential.provider.path=${HADOOP_CREDENTIAL_PROVIDER_PATH}" \
            --conf spark.hadoop.hadoop.security.credential.clear-text-fallback=false \
            "${PIPELINE_DIR}/gold/popular_keywords.py" \
            --cutoff-epoch "${search_cutoff}" \
            --search-root "${HDFS_SEARCH_BRONZE_ROOT}" \
            --jdbc-url "${USER_JDBC_URL}" \
            --db-user "${USER_DB_USER}" \
            --password-alias "${USER_DB_PASSWORD_ALIAS:-enshora.user.keywords.db.password}"
        ;;
    gold-batch)
        exec 9>"${HOME}/.enshora-gold-batch.lock"
        flock -n 9 || { echo "이미 실행 중인 Gold 배치가 있습니다." >&2; exit 1; }
        common+=(--conf spark.yarn.submit.waitAppCompletion=true)
        if [[ "${GOLD_PREVIEW:-0}" != 1 ]]; then
            app_tag="enshora-gold-production"
            running="$("${YARN_BIN}" application -list -appStates SUBMITTED,ACCEPTED,RUNNING -appTags "${app_tag}")"
            grep -q 'Total number of applications' <<<"${running}" || exit 1
            if grep -q 'application_' <<<"${running}"; then
                echo "이미 실행 중인 운영 Gold YARN 작업이 있습니다." >&2
                exit 1
            fi
            common+=(--conf "spark.yarn.tags=${app_tag}")
        fi
        if [[ -n "${GOLD_BROADCAST_ID:-}" && ! "${GOLD_BROADCAST_ID}" =~ ^[1-9][0-9]*$ ]]; then
            echo "GOLD_BROADCAST_ID must be a positive integer." >&2
            exit 2
        fi
        required=()
        if [[ -z "${GOLD_REPLAY_RUN_ID:-}" ]]; then
            required+=(END_GRACE_MINUTES REPROCESS_DAYS)
        elif [[ "${GOLD_PREVIEW:-0}" == 1 || -n "${GOLD_BROADCAST_ID:-}" ]]; then
            echo "GOLD_REPLAY_RUN_ID는 미리보기·방송 지정과 함께 사용할 수 없습니다." >&2
            exit 2
        fi
        if [[ "${GOLD_PREVIEW:-0}" != 1 ]]; then
            required+=(ADMIN_JDBC_URL ADMIN_DB_USER HADOOP_CREDENTIAL_PROVIDER_PATH)
        fi
        for key in "${required[@]}"; do
            if [[ -z "${!key:-}" ]]; then
                echo "[오류] ${key} 설정이 필요합니다." >&2
                exit 1
            fi
        done
        gold_args=()
        if [[ -z "${GOLD_REPLAY_RUN_ID:-}" ]]; then
            case "${GOLD_SENTIMENT_MODE:-legacy}" in
                legacy) ;;
                kcelectra)
                    if [[ ! "${KCELECTRA_HDFS_ARCHIVE:-}" =~ ^hdfs://[^[:space:],\#]+\.tar\.gz$ ]]; then
                        echo "KCELECTRA_HDFS_ARCHIVE에는 HDFS tar.gz URI가 필요합니다." >&2
                        exit 2
                    fi
                    if [[ ! "${KCELECTRA_BATCH_SIZE:-16}" =~ ^[1-9][0-9]*$ ]]; then
                        echo "KCELECTRA_BATCH_SIZE는 양수여야 합니다." >&2
                        exit 2
                    fi
                    driver_overhead="${KCELECTRA_DRIVER_OVERHEAD_MIB:-1536}"
                    if [[ ! "${driver_overhead}" =~ ^[1-9][0-9]*$ ]]; then
                        echo "KCELECTRA_DRIVER_OVERHEAD_MIB는 양수여야 합니다." >&2
                        exit 2
                    fi
                    gold_args+=(
                        --archives "${KCELECTRA_HDFS_ARCHIVE}#enshora-kcelectra"
                        --driver-memory 512m
                        --conf "spark.driver.memoryOverhead=${driver_overhead}"
                    )
                    ;;
                *)
                    echo "GOLD_SENTIMENT_MODE는 legacy 또는 kcelectra여야 합니다." >&2
                    exit 2
                    ;;
            esac
            "${SPARK_SUBMIT}" "${common[@]}" \
                --name "Enshora Silver compaction" \
                --conf "spark.yarn.appMasterEnv.HDFS_BRONZE_ROOT=${HDFS_BRONZE_ROOT}" \
                --conf "spark.yarn.appMasterEnv.WATCH_EXCLUDED_IDS=${WATCH_EXCLUDED_IDS-1}" \
                --conf "spark.yarn.appMasterEnv.HDFS_SILVER_ROOT=${HDFS_SILVER_ROOT}" \
                "${PIPELINE_DIR}/silver/silver_compact.py"
        fi
        "${SPARK_SUBMIT}" "${common[@]}" \
            "${gold_args[@]}" \
            --name "Enshora Gold broadcast batch" \
            --conf "spark.hadoop.hadoop.security.credential.provider.path=${HADOOP_CREDENTIAL_PROVIDER_PATH:-}" \
            --conf "spark.yarn.appMasterEnv.ADMIN_JDBC_URL=${ADMIN_JDBC_URL:-}" \
            --conf "spark.yarn.appMasterEnv.ADMIN_DB_USER=${ADMIN_DB_USER:-}" \
            --conf "spark.yarn.appMasterEnv.ADMIN_DB_PASSWORD_ALIAS=${ADMIN_DB_PASSWORD_ALIAS:-enshora.admin.db.password}" \
            --conf "spark.yarn.appMasterEnv.KNU_LEXICON_PATH=${KNU_LEXICON_PATH:-}" \
            --conf "spark.yarn.appMasterEnv.KNU_POSITIVE_THRESHOLD=${KNU_POSITIVE_THRESHOLD:-0}" \
            --conf "spark.yarn.appMasterEnv.KNU_NEGATIVE_THRESHOLD=${KNU_NEGATIVE_THRESHOLD:-0}" \
            --conf "spark.yarn.appMasterEnv.GOLD_SENTIMENT_MODE=${GOLD_SENTIMENT_MODE:-legacy}" \
            --conf "spark.yarn.appMasterEnv.KCELECTRA_BATCH_SIZE=${KCELECTRA_BATCH_SIZE:-16}" \
            --conf "spark.yarn.appMasterEnv.END_GRACE_MINUTES=${END_GRACE_MINUTES:-}" \
            --conf "spark.yarn.appMasterEnv.REPROCESS_DAYS=${REPROCESS_DAYS:-}" \
            --conf "spark.yarn.appMasterEnv.GOLD_PREVIEW=${GOLD_PREVIEW:-0}" \
            --conf "spark.yarn.appMasterEnv.GOLD_BROADCAST_ID=${GOLD_BROADCAST_ID:-}" \
            --conf "spark.yarn.appMasterEnv.HDFS_BRONZE_ROOT=${HDFS_BRONZE_ROOT}" \
            --conf "spark.yarn.appMasterEnv.HDFS_SILVER_ROOT=${HDFS_SILVER_ROOT}" \
            --conf "spark.yarn.appMasterEnv.HDFS_CHAT_BRONZE_ROOT=${HDFS_CHAT_BRONZE_ROOT}" \
            --conf "spark.yarn.appMasterEnv.HDFS_CHAT_GOLD_ROOT=${HDFS_CHAT_GOLD_ROOT}" \
            --conf "spark.yarn.appMasterEnv.HDFS_ANALYTICS_GOLD_ROOT=${HDFS_ANALYTICS_GOLD_ROOT}" \
            --conf "spark.yarn.appMasterEnv.GOLD_REPLAY_RUN_ID=${GOLD_REPLAY_RUN_ID:-}" \
            "${PIPELINE_DIR}/gold/gold_batch.py"
        ;;
esac
