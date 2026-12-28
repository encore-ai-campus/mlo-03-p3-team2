# 003-kafka-topology — MSA 분리 선행 Kafka 토픽·키·파티션·컨슈머 그룹 표준화 (R3)

## 의도 및 배경
- 현재 `backend/user/` 단일 앱과 단일 `enshora` DB에 도메인이 모여 있는 상태에서, 향후 4개 MSA 서비스(`user`·`live`·`video`·`admin`)와 4개 논리 DB 분리 전에 Kafka 토픽 계약을 먼저 고정합니다.
- Debezium CDC(SMT 직결 방식) 기반으로 단일 DB에서 4개 DB로 전환할 때 하위 컨슈머(MongoDB·Elasticsearch·Spark·Admin·서비스별 조회본)의 토픽·그룹·오프셋 변경이 없도록 합니다.

## 확정 계약 (요약)
- **네이밍**: `enshora.<domain>.<entity>.v1` (물리 DB명·서비스명 제외)
- **토픽 9개 / 총 18파티션 (`RF=1`, `kafka-01` 단일 KRaft 기준)**:
  - `compact` (3개): `enshora.catalog.product.v1`(2), `enshora.live.broadcast.v1`(2), `enshora.video.asset.v1`(2)
  - `delete` (6개): `enshora.live.broadcast-product.v1`(1, 7일), `enshora.live.chat.v1`(3, 24h), `enshora.live.like.v1`(3, 48h), `enshora.live.viewer.v1`(2, 24h), `enshora.commerce.order.v1`(2, 7일), `enshora.commerce.order-item.v1`(1, 7일)
- **CDC 제외 테이블**: `users`, `carts`, `cart_items`, `popular_keywords`, 향후 `admin` 통계 테이블
- **메시지 진화 정책**: 초기에는 **두꺼운 메시지(Fat, Debezium 스냅샷)**로 운영하고, 추후 필요 시 엔티티 상태 토픽에 한해 별도 알림 토픽 또는 `.v2`로 **얇은 메시지(Thin)**를 선택 도입합니다. 이력성 이벤트(`chat`·`like`·`viewer`·`order`·`order-item`)는 Fat을 유지합니다.

## 작업 산출물
- `infra/kafka/create-topics.sh`: 9개 논리 도메인 토픽 멱등 생성 스크립트
- `docs/kafka/README.md` 및 담당 MSA별 가이드 4종(`user.md`, `live.md`, `video.md`, `admin.md`)
- `kafka-01`(`192.168.0.180:9092`) 실제 토픽 9개 사전 생성

## 데이터 호환성 및 롤백 절차
- **호환성**:
  - DB 분리 시 기존 엔티티 PK(`products.id`, `broadcasts.id`, `orders.id`)를 보존하고, Debezium `ByLogicalTableRouter` SMT에 **`key.enforce.uniqueness=false`**를 지정해 원본 DB 식별자가 키에 붙지 않도록 합니다. `message.key.columns`의 키 컬럼 구성은 유지하고 DB 분리 시 테이블 선택자(정규식 `.*<table>:<key_col>`)를 맞춥니다.
  - 기존 `pipeline/mongodb/consumer.py`는 현재 `op in ("c", "u")`만 허용하므로, Debezium 연결 전 `op="r"`(스냅샷)·`op="d"`(삭제)·tombstone(`null`) 처리 보강 후 `KAFKA_PRODUCT_TOPIC=enshora.catalog.product.v1`로 전환합니다.
- **롤백**: 현재 발행기·컨슈머 미연결 상태의 빈 토픽 사전 생성이므로, 문제 시 `/etc/kafka/bin/kafka-topics.sh --bootstrap-server 192.168.0.180:9092 --delete --topic <토픽명>`으로 즉시 제거 가능하며 기존 운영 서비스(`user:8000`, `enshora` DB)에 영향이 없습니다.

## 검증 계획
- `kafka-01`에서 `/etc/kafka/bin/kafka-topics.sh --bootstrap-server 192.168.0.180:9092 --describe --exclude-internal`로 9개 토픽·18파티션·보관 정책 확인
- `bash -n infra/kafka/create-topics.sh` 문법 검증
- 팀원별 `docs/kafka/*.md` 문서와 `SPEC.md`·`001_schema.sql`·`architecture.svg` 간 사실 정합성 교차 검증
