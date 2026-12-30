#!/usr/bin/env bash
# Jenkins에서 gw-01의 Hadoop 실행 계정으로 호출한다.
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
case "${1:-}" in
    bronze)
        for mode in raw chat; do
            bash submit.sh "bronze-${mode}"
        done
        exit 0
        ;;
    gold-preview)
        exec 8>"${HOME}/.enshora-gold-cycle.lock"
        flock -n 8 || exit 1
        export GOLD_PREVIEW=1
        export HDFS_SILVER_ROOT=/test/enshora-gold-jenkins-preview/silver
        export END_GRACE_MINUTES="${END_GRACE_MINUTES:-15}"
        export REPROCESS_DAYS="${REPROCESS_DAYS:-2}"
        ;;
    *)
        echo "사용법: bash run_cycle.sh {bronze|gold-preview}" >&2
        exit 2
        ;;
esac

for mode in raw chat; do
    apps="$("${YARN_BIN:-/opt/hadoop/bin/yarn}" application -list -appStates RUNNING -appTags "enshora-bronze-${mode}-v1")"
    if ! grep -Eq '^[[:space:]]*application_' <<<"${apps}"; then
        echo "Bronze ${mode} 실행 대기 중입니다." >&2
        exit 1
    fi
    checkpoint="${HDFS_CHECKPOINT_ROOT:-/checkpoints/enshora}/bronze-${mode}-v1"
    hdfs dfs -test -e "${checkpoint}/commits/0" || {
        hdfs dfs -ls "${checkpoint}/commits" | grep -E '/[0-9]+$' >/dev/null
    }
done

bash submit.sh gold-batch
