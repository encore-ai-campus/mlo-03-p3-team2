# Enshora 데이터 파이프라인 (`pipeline/`)

이 폴더는 Kafka · Hadoop · Spark 등 데이터 파이프라인 워커·컨슈머 및 스트리밍/배치 잡 코드를 모아 두는 곳입니다.

> 서버 설치·부트스트랩 및 네트워크/배포 설정은 [infra/](../infra/README.md)에서 관리합니다.

## 구성

```text
pipeline/
├── README.md        # 이 안내 문서
└── logstash/        # Kafka → stdout 테스트용 Logstash 파이프라인 설정 (Kafka Connect ES Sink로 대체)
```

- **상품 CDC → MongoDB / Elasticsearch 동기화**: Kafka Connect(`kafka-01:8083`)의 Debezium MariaDB Source(`3.8.0.Final`) + MongoDB Sink(`3.2.0`) + Confluent ES Sink(`16.0.1`)로 통합 운영합니다([infra/vm-bootstrap/roles/10-kafka-sink-plugins.sh](../infra/vm-bootstrap/roles/10-kafka-sink-plugins.sh)).
- **[logstash/](logstash/pipeline.conf)**: 과거 테스트용 Logstash 파이프라인 설정입니다.
- 향후 Admin 실시간 컨슈머 및 Hadoop · Spark 스트리밍/배치 잡을 이 폴더 아래에 역할별로 추가합니다.
