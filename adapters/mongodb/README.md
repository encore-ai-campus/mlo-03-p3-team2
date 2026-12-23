# MongoDB 상품 이벤트 컨슈머

FastAPI가 발행하는 [상품 이벤트](../../backend/docs/product-events.md)를 구독합니다.
등록·수정 이벤트의 `after` 전체를 `after.id`와 같은 값의 MongoDB `_id`로 upsert합니다.
MongoDB 쓰기 성공을 확인하면 해당 메시지의 Kafka 오프셋을 동기 커밋합니다.

## 실행

저장소 루트에서 의존성을 설치합니다.

```sh
python -m pip install -r adapters/mongodb/requirements.txt
```

실행 환경에 다음 변수를 설정합니다. 인증 정보가 포함된 URI는 비밀값으로 주입합니다.

| 변수 | 값 |
| --- | --- |
| `MONGODB_URI` | 필수. 팀 MongoDB 접속 URI 전체를 지정합니다. `authSource`는 인증 DB를 지정합니다. |
| `KAFKA_BOOTSTRAP_SERVERS` | 필수. 발행자와 같은 Kafka 브로커 주소를 사용합니다. |
| `MONGODB_DATABASE` | 대상 DB. 기본값 `enshora`. |
| `MONGODB_COLLECTION` | 대상 컬렉션. 기본값 `products`. |
| `KAFKA_PRODUCT_TOPIC` | 상품 토픽. 기본값 `product-events`. |
| `KAFKA_CONSUMER_GROUP_ID` | 컨슈머 그룹. 기본값 `enshora-products-mongodb`. |

```sh
python -m adapters.mongodb.consumer
```

새 컨슈머 그룹은 토픽에 남아 있는 가장 오래된 이벤트부터 읽습니다. 메시지 검증,
MongoDB 저장 또는 Kafka 커밋에 실패하면 해당 위치를 로그에 남기고 종료합니다.
원인을 해결한 뒤 같은 그룹으로 실행하면 마지막으로 커밋한 위치부터 이어 읽습니다.
저장 후 커밋 전에 종료되어 이벤트를 다시 읽어도 같은 상품 문서를 갱신합니다.
토픽에 이벤트가 없는 기존 상품은 초기 적재가 필요합니다.
