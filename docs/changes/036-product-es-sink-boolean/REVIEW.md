# 상품 Elasticsearch Sink 복구 결과

[변경 계획](PLAN.md)

## 장애와 운영 조치

- 2026-12-30 09:42(KST) 이후 첫 메시지(파티션 0 offset 4329, 파티션 1 offset 4503)에서 `enshora-user-products-es-sink-v2` task가 `FAILED`가 됐다. 10,014건이 밀렸고 DLQ 토픽은 없었다.
- 작업자 승인 후 커넥터를 정지하고 기존 색인 4,417건을 `backup-enshora.catalog.product.v2-20261230`으로 복사해 내용 일치를 확인했다.
- 기존 색인을 삭제하고 같은 이름으로 명시적 매핑을 적용한 뒤 Cast를 추가하고 커넥터를 재개했다.

## 확인 결과

- task는 `RUNNING`, lag는 0이다. 새 색인 4,377건은 운영 DB와 일치하며 이전 색인에만 있던 상품 40건은 정리됐다.
- 비교한 9개 필드(`id`, `category_id`, `product_key`, `name`, `image_url`, `list_price`, `discount_rate`, `stock_qty`, `is_free_shipping`)의 값 차이는 0건이다.
- 백엔드 코드에서 이 색인을 읽는 곳은 없다. Kibana 등 외부 사용 여부는 미확인이다.
- Connect 설정 검증 API 오류는 0건이었다. 숫자 `1`이 다시 들어올 때 Cast가 변환하는지는 실제로 시험하지 못했다.

## 남은 과제

- 커넥터 `FAILED` 알림은 이자연이 037 작업으로 추가한다. DLQ는 검색 화면이 이 색인을 읽게 될 때 다시 검토한다.
- 백업 색인 정리 시점을 결정한다.
- `products` 재생성 이유는 User 백엔드 담당(전희정)에게 확인한다.
