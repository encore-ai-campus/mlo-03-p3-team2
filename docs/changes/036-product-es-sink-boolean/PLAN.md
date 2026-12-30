# 상품 Elasticsearch Sink 불리언 매핑

- 위험도 R3
- 담당 이자연
- 상태 운영 반영 완료

## 목적과 원인

- 상품 CDC의 무료배송 필드 형식이 바뀌어도 Elasticsearch Sink가 적재를 이어가도록 한다.
- 2026-12-30 09:21(KST) `enshora_user.products`를 `BOOLEAN` 표기 DDL로 재생성했다.
- DB의 실제 형식은 전후 모두 `tinyint(1)`이지만 Debezium은 `is_free_shipping`을 `1`에서 `true`로 바꿔 발행했다.
- 동적 매핑이 해당 필드를 `long`으로 잡은 기존 색인에서 쓰기가 실패했다.

## 변경 계약과 데이터 호환성

- 커넥터 등록 전에 [색인 예시](../../../backend/user/sync/product-es-index.example.json)로 `enshora.catalog.product.v2`를 만들고 `is_free_shipping`을 `boolean`으로 지정한다.
- [Sink 설정](../../../backend/user/sync/product-es-sink.example.json)은 `extractAfter`, `extractKey` 뒤에 Cast를 적용해 숫자와 참/거짓을 `boolean`으로 맞춘다.
- 기존 색인의 필드 형식은 바꿀 수 없으므로 백업과 내용 일치 확인 후 동일 이름으로 새 색인을 만든다.
- 백업 `backup-enshora.catalog.product.v2-20261230`은 조치 전 상품 상태를 담고 있다.

## 롤백

1. 커넥터를 정지한다.
2. 운영 색인을 이전 `long` 매핑으로 다시 만들고 백업 색인에서 reindex로 복원한다.
3. Cast를 제거하고, 백업 이후 변경분을 다시 읽도록 offset을 파티션 0은 4329, 파티션 1은 4503으로 되돌린 뒤 커넥터를 재개한다.
4. 되돌리면 `true` 메시지에서 Sink task가 다시 멈춘다.

## 인수 조건

- Sink task가 `RUNNING`이고 Kafka lag가 0이다.
- 색인과 운영 DB의 상품 건수 및 비교 대상 9개 필드의 값이 일치한다.
