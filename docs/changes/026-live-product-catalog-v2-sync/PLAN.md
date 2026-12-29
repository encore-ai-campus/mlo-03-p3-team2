# 026 — Live 상품 동기화 v2 재개 계획

- 등급: R3 | 담당: 이세훈 | 상태: 작업자 승인 · 운영 검증 완료
- 관련 작업: [#230 7번](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/230), [015 운영 기록](../015-user-demo-data-cutover/REVIEW.md), [018 운영 기록](../018-remove-channel-and-follows/REVIEW.md)
- 공유 대상: 조경호(Kafka·Jenkins), 전희정(User 상품 CDC)

## 목적과 설정
- User DB 상품 변경은 Debezium을 통해 v2 토픽으로 발행된다. Live 상품 워커도 해당 토픽을 소비한다.
- 로컬 `backend/live/.env`와 Jenkins 폴더의 `enshora-live-env`에서 동일한 두 키를 설정한다.
- `KAFKA_PRODUCT_TOPIC=enshora.catalog.product.v2`
- `KAFKA_PRODUCT_GROUP_ID=enshora-live-product-catalog-v2`
- `backend/live/config.py` 기본값과 `.env.example`도 같은 값으로 맞춰, 두 키가 빠져도 v1을 구독하지 않게 한다.
- 기존 브로커 `192.168.0.180:9092`와 Live DB `enshora_live`를 사용한다.

## 적용 및 검증
- 적용 직전 v2 그룹의 파티션별 커밋 위치와 브로커 끝 위치를 확인한다.
- 현행 운영 릴리스의 설정에 두 키를 반영하고 상품 동기화 서비스만 재시작한다.
- 운영 v2 그룹의 기존 커밋 위치에서 계속 읽는다. Kafka 오프셋 관리 명령을 사용하지 않는다.
- 운영 워커 가입, 모든 파티션의 lag 0, Live 헬스 및 DB 조회본 저장 위치를 확인한다.
- 다음 Jenkins 배포에도 두 키가 적용되도록 자격 증명의 ID와 나머지 내용을 보존한다.

## 데이터 호환성 및 복구
- 기존 v2 커밋 위치는 Live DB에 반영된 각 파티션의 최대 위치 다음이다.
- 워커는 Live DB 트랜잭션 커밋 뒤 Kafka의 다음 위치를 커밋한다.
- 적용 실패 시 동기화 워커를 멈추고 설정·로그·커밋 위치를 점검한다.
- v2 쓰기 시작 전에는 보호된 설정 백업으로 복구할 수 있다.
- v2 쓰기 시작 후에는 조회본의 저장 위치를 보존하고 같은 그룹에서 재개한다. v1은 별도 토픽이므로 문제 원인을 확인하기 전에 v1 워커를 켜지 않는다.
