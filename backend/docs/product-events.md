# 상품 등록·수정과 Kafka 이벤트

상품을 등록하거나 수정하면 MariaDB에 커밋한 뒤 Kafka에 이벤트를 발행합니다.
두 API는 테스트를 위해 로그인 없이 호출할 수 있습니다. 주소를 아는 누구나 상품을 등록하고
수정할 수 있으므로 테스트가 끝나면 관리자 인증을 다시 적용합니다.

## API

### `POST /api/products`

```json
{
  "product_key": "demo:pasta-kit",
  "broadcast_id": 1,
  "name": "버섯 크림 파스타 밀키트",
  "price": 12900,
  "description": null,
  "image_url": "/api/products/images/1"
}
```

`description`과 `image_url`은 생략할 수 있습니다. 성공하면 `201`과 저장된 상품을 반환합니다.
방송이 없으면 `404 BROADCAST_NOT_FOUND`, `product_key`가 중복되면
`409 PRODUCT_ALREADY_EXISTS`를 반환합니다.

### `PUT /api/products/{product_id}`

`name`, `price`, `description`, `image_url` 전체를 교체하므로 네 항목을 모두 보냅니다.
설명이나 이미지를 비우려면 `null`을 보냅니다. `product_key`와 방송은 수정할 수 없습니다.
상품이 없으면 `404 PRODUCT_NOT_FOUND`를 반환합니다.

## 이벤트

| 항목 | 값 |
| --- | --- |
| 토픽 | `KAFKA_PRODUCT_TOPIC` (기본값 `product-events`) |
| 메시지 키 | 상품 `id` 문자열 |
| `op` | 등록 `c`, 수정 `u` |
| `before` | 항상 `null` |
| `after` | 저장된 상품 전체. API 응답과 같습니다. |

```json
{
  "op": "c",
  "before": null,
  "after": {
    "id": 29836,
    "product_key": "demo:pasta-kit",
    "broadcast_id": 1,
    "broadcast_key": "KURLY_907_VEGETABLE",
    "broadcast_title": "마켓컬리 - 채소",
    "name": "버섯 크림 파스타 밀키트",
    "price": 12900,
    "description": null,
    "image_url": "/api/products/images/1",
    "created_at": "2026-12-23T03:00:00",
    "updated_at": "2026-12-23T03:00:00"
  }
}
```

시각은 시간대 표기가 없는 UTC입니다. Elasticsearch에 색인할 때는 `id`를 `product_id`로,
`name`을 `product_name`으로 바꿉니다. 컨슈머는 `after.id`를 문서 ID로 사용해 중복 메시지를
덮어씁니다.

## 설정

`KAFKA_BOOTSTRAP_SERVERS`에 브로커 주소를 지정합니다. 비어 있으면 상품은 저장하고
이벤트는 발행하지 않으며 경고 로그를 남깁니다. 토픽은 미리 생성합니다.

## 한계

- 발행에 실패해도 상품 저장은 유지되고 API는 성공으로 응답합니다. 약 5초 동안 전송을
  시도한 뒤 `상품 이벤트 발행 실패` 로그에 상품 ID를 남깁니다. 자동 재발행은 없습니다.
- DB 커밋과 발행 사이에 서버가 종료되면 이벤트가 유실되며 로그도 남지 않습니다.
- 같은 상품을 동시에 수정하면 DB 커밋 순서와 이벤트 순서가 다를 수 있습니다.
- 크롤러처럼 DB에 직접 저장한 상품은 이벤트가 발행되지 않습니다.
