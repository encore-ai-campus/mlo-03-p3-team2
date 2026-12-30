# Enshora 데이터 파이프라인 (`pipeline/`)

이 폴더는 Kafka · Hadoop · Spark 등 데이터 파이프라인 워커·컨슈머 및 스트리밍/배치 잡 코드를 모아 두는 곳입니다.

> 서버 설치·부트스트랩 및 네트워크/배포 설정은 [infra/](../infra/README.md)에서 관리합니다.

## 구성

```text
pipeline/
├── README.md        # 이 안내 문서
├── logstash/        # Kafka → stdout 테스트용 Logstash 설정 (Kafka Connect ES Sink로 대체)
└── spark/           # Kafka CDC → HDFS Bronze, 종료 방송 Gold 집계 (감성 분석은 보류)
```

- **상품 CDC → MongoDB / Elasticsearch 동기화**: Kafka Connect(`kafka-01:8083`)의 Debezium MariaDB Source(`3.8.0.Final`) + MongoDB Sink(`3.2.0`) + Confluent ES Sink(`16.0.1`)로 통합 운영합니다([install](../infra/vm-bootstrap/install/10-kafka-sink-plugins.sh) · [configure](../infra/vm-bootstrap/configure/10-kafka-sink-plugins.sh)).
- **[logstash/](logstash/pipeline.conf)**: 과거 테스트용 Logstash 파이프라인 설정입니다.
- [spark/](spark/README.md): YARN cluster mode로 실행하는 Bronze 스트리밍, 종료 방송 Gold 배치입니다. 채팅 원문 삭제와 감성사전 적용은 보류 중입니다. KNU 사전은 외부 파일 경로로 읽고 저장소에는 넣지 않습니다.
- [script/](script/README.md) — gw-01 Spark 타이머 운영 안내

## Spark 임시 구현 범위

- `spark/bronze_stream.py`가 일반 CDC와 채팅 CDC를 별도 checkpoint로 HDFS에 적재합니다. 채팅 Bronze는 방송별 폴더로 나누고, 채팅 및 주문 CDC Bronze에서 `user_id`를 제거합니다. `gold-batch`가 필요한 entity의 최신 상태를 Silver snapshot으로 만듭니다.
- `spark/gold_batch.py`는 유예시간을 지난 종료 방송을 재집계해 `admin_analytics_results`에 멱등 upsert합니다. KNU 사전 경로가 비어 있으면 감성 컬럼을 `NULL`로 남깁니다. KNU 기준선은 학습 모델이 아닙니다.
- Spark 코드는 로컬에서 실행하지 않습니다. `gw-01`에서 제출하면 `spark-submit --master yarn --deploy-mode cluster`로 YARN에서 driver와 executor가 실행됩니다. `gw-01`의 systemd 타이머가 Bronze 두 앱의 상태 확인·재제출과 Gold 예약 실행을 담당합니다.

운영 connector 재설정, HDFS 디렉터리·ACL 준비, JCEKS CredentialProvider와 Admin DB 쓰기 계정 설정은 이 코드와 별도의 적용 절차입니다. 실행 전에 [Spark 잡 안내](spark/README.md)와 [016 계획](../docs/changes/016-spark-gold-ml-ingestion/PLAN.md)을 확인하세요.
