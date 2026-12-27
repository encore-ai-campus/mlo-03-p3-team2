# Enshora 데이터 파이프라인 (`pipeline/`)

이 폴더는 Kafka · Hadoop · Spark 등 데이터 파이프라인 워커·컨슈머 및 스트리밍/배치 잡 코드를 모아 두는 곳입니다.

> 서버 설치·부트스트랩 및 네트워크/배포 설정은 [infra/](../infra/README.md)에서 관리합니다.

## 구성

```text
pipeline/
├── README.md        # 이 안내 문서
├── mongodb/         # Kafka(product-events) → MongoDB 상품 이벤트 컨슈머
└── logstash/        # Kafka → stdout 테스트용 Logstash 파이프라인 설정 (향후 Kafka 컨슈머로 대체 예정)
```

- **[mongodb/](mongodb/README.md)**: Kafka 상품 등록·수정 이벤트를 구독해 MongoDB `enshora.products`에 동기화하는 컨슈머 워커
- **[logstash/](logstash/pipeline.conf)**: Kafka 토픽을 구독하는 테스트용 Logstash 파이프라인 설정 (향후 Elasticsearch 적재용 Python Kafka 컨슈머로 대체 예정)
- 향후 Hadoop · Spark 등 데이터 파이프라인 잡도 이 폴더 아래에 역할별 디렉터리로 추가합니다.
