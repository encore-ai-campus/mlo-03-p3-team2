#!/usr/bin/env bash
# 인자에 따라 기본, user-v2, security 또는 search 토픽을 생성
# 실행 위치: kafka-01 VM (192.168.0.180) 또는 kafka-topics.sh가 설치된 호스트
# 선택 환경변수:
#   BOOTSTRAP_SERVERS (기본: 192.168.0.180:9092)
#   KAFKA_TOPICS_BIN  (기본: /etc/kafka/bin/kafka-topics.sh)
#   REPLICATION_FACTOR (기본: 1)

set -euo pipefail

BOOTSTRAP_SERVERS="${BOOTSTRAP_SERVERS:-192.168.0.180:9092}"
KAFKA_TOPICS_BIN="${KAFKA_TOPICS_BIN:-/etc/kafka/bin/kafka-topics.sh}"
REPLICATION_FACTOR="${REPLICATION_FACTOR:-1}"

if [ ! -x "${KAFKA_TOPICS_BIN}" ]; then
    echo "[오류] 실행 가능한 kafka-topics.sh를 찾을 수 없습니다: ${KAFKA_TOPICS_BIN}"
    exit 1
fi

create_compact_topic() {
    local topic="$1"
    local partitions="$2"
    echo "[생성/확인] ${topic} (partitions=${partitions}, cleanup=compact, delete.retention.ms=604800000)"
    "${KAFKA_TOPICS_BIN}" \
        --bootstrap-server "${BOOTSTRAP_SERVERS}" \
        --create --if-not-exists \
        --topic "${topic}" \
        --partitions "${partitions}" \
        --replication-factor "${REPLICATION_FACTOR}" \
        --config cleanup.policy=compact \
        --config delete.retention.ms=604800000
}

create_delete_topic() {
    local topic="$1"
    local partitions="$2"
    local retention_ms="$3"
    echo "[생성/확인] ${topic} (partitions=${partitions}, cleanup=delete, retention.ms=${retention_ms})"
    "${KAFKA_TOPICS_BIN}" \
        --bootstrap-server "${BOOTSTRAP_SERVERS}" \
        --create --if-not-exists \
        --topic "${topic}" \
        --partitions "${partitions}" \
        --replication-factor "${REPLICATION_FACTOR}" \
        --config cleanup.policy=delete \
        --config "retention.ms=${retention_ms}"
}

case "${1:-}" in
    user-v2)
        create_compact_topic "enshora.catalog.product.v2" 2
        create_delete_topic "enshora.commerce.order.v2" 2 604800000
        create_delete_topic "enshora.commerce.order-item.v2" 1 604800000
        create_delete_topic "enshora.catalog.product-view.v2" 1 604800000
        exit 0
        ;;
    security)
        create_delete_topic "enshora.security.network.v1" 2 604800000
        exit 0
        ;;
    search)
        create_delete_topic "enshora.catalog.search-event.v1" 1 604800000
        exit 0
        ;;
    '') ;;
    *)
        echo "사용법: $0 [user-v2|security|search]" >&2
        exit 2
        ;;
esac

# 1. 상태 동기화(compact) 토픽 — 최신 상태 유지, tombstone 7일 보관
create_compact_topic "enshora.catalog.product.v1" 2
create_compact_topic "enshora.live.broadcast.v1"  2
create_compact_topic "enshora.live.studio-session.v1" 1
create_compact_topic "enshora.video.asset.v1"     2

# 2. 이력·실시간 스트림(delete) 토픽
create_delete_topic "enshora.live.broadcast-product.v1" 1 604800000  # 7일
create_delete_topic "enshora.live.chat.v1"              3 86400000   # 24시간
create_delete_topic "enshora.live.like.v1"              3 172800000  # 48시간
create_delete_topic "enshora.live.viewer.v1"            2 86400000   # 24시간
create_delete_topic "enshora.live.watch.v1"             2 604800000  # 7일
create_delete_topic "enshora.commerce.order.v1"         2 604800000  # 7일
create_delete_topic "enshora.commerce.order-item.v1"    1 604800000  # 7일

echo ""
echo "=== 생성 완료 토픽 상태 (${BOOTSTRAP_SERVERS}) ==="
"${KAFKA_TOPICS_BIN}" \
    --bootstrap-server "${BOOTSTRAP_SERVERS}" \
    --describe --exclude-internal
