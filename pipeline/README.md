# Enshora 데이터 파이프라인 (`pipeline/`)

이 폴더는 Kafka · Hadoop · Spark 등 데이터 파이프라인 워커·컨슈머 및 스트리밍/배치 잡 코드를 모아 두는 곳입니다.

> 서버 설치·부트스트랩 및 네트워크/배포 설정은 [infra/](../infra/README.md)에서 관리합니다.

## 구성

```text
pipeline/
├── README.md        # 이 안내 문서
├── common/          # 두 단계 이상에서 같이 쓰는 코드
├── bronze/          # Kafka CDC → HDFS Bronze
├── silver/          # Bronze → 중복 제거·최신 상태 정리 → Silver
├── gold/            # Silver → 방송·날짜별 집계 → Gold, Admin DB
├── ai_ready/        # Gold → 모델 학습용 데이터 (보류)
├── validation/      # 단계별 결과 검증과 회귀 테스트
├── script/          # Spark 제출 스크립트와 gw-01 예약 실행 파일
└── spark/           # 아직 나누지 않은 gold_batch.py와 Spark 잡 안내 (감성 분석은 보류)
```

## 단계별 폴더

처리 순서는 `bronze → silver → gold → ai_ready`이며, `common`과 `validation`은 모든 단계에서 사용합니다.

- 기존 `spark/` 코드를 단계별 폴더로 옮겼고, 나눠야 하는 `gold_batch.py`만 `spark/`에 남아 있습니다.
- 한 단계에서만 쓰는 코드는 그 단계 폴더에, 두 단계 이상에서 쓰는 코드만 `common/`에 둡니다.
- Python에서 바로 import할 수 있도록 폴더와 파일 이름에 번호를 붙이지 않습니다.
- `ai_ready/`의 후보 작업과 시작 조건은 [안내 문서](ai_ready/README.md)에 있습니다.

옮긴 파일과 `gold_batch.py`를 나눌 방법은 [Spark 잡 안내](spark/README.md#폴더-이동)에 있습니다.

## 현재 구성 요소

- **상품 CDC → MongoDB / Elasticsearch 동기화**: Kafka Connect(`kafka-01:8083`)의 Debezium MariaDB Source(`3.8.0.Final`) + MongoDB Sink(`3.2.0`) + Confluent ES Sink(`16.0.1`)로 통합 운영합니다([10-kafka-sink-plugins.sh](../infra/vm-bootstrap/10-kafka-sink-plugins.sh)).
- [spark/](spark/README.md): YARN cluster mode로 실행하는 Bronze 스트리밍, 종료 방송 Gold 배치입니다. 채팅 원문 삭제와 감성사전 적용은 보류 중입니다. KNU 사전은 외부 파일 경로로 읽고 저장소에는 넣지 않습니다.
- **패시브 IDS 보안 메달리온 (`bronze/security_bronze.py` · `silver/security_silver.py` · `gold/security_gold.py`)**: `enshora.security.network.v1` 토픽을 `trigger(availableNow=True)` 증분 스트리밍과 배치로 `/bronze`·`/silver`·`/gold/enshora/security`에 적재합니다(`script/submit_security.sh {bronze|silver|gold|all}`, 상세: [062 계획](../docs/changes/062-security-medallion-pipeline/PLAN.md)).
- [script/](script/README.md) — gw-01 Spark 타이머 운영 안내

## Spark 임시 구현 범위

- `bronze/bronze_stream.py`가 일반 CDC와 채팅 CDC를 별도 checkpoint로 HDFS에 적재합니다. 채팅 Bronze는 방송별 폴더로 나누고, 채팅 및 주문 CDC Bronze에서 `user_id`를 제거합니다. `gold-batch`가 필요한 entity의 최신 상태를 Silver snapshot으로 만듭니다.
- `spark/gold_batch.py`는 유예시간을 지난 종료 방송을 재집계해 `admin_analytics_results`에 멱등 upsert합니다. KNU 사전 경로가 비어 있으면 감성 컬럼을 `NULL`로 남깁니다. KNU 기준선은 학습 모델이 아닙니다.
- Spark 코드는 로컬에서 실행하지 않습니다. `gw-01`에서 제출하면 `spark-submit --master yarn --deploy-mode cluster`로 YARN에서 driver와 executor가 실행됩니다. `gw-01`의 systemd 타이머가 Bronze 두 앱의 상태 확인·재제출과 Gold 예약 실행을 담당합니다.

운영 connector 재설정, HDFS 디렉터리·ACL 준비, JCEKS CredentialProvider와 Admin DB 쓰기 계정 설정은 이 코드와 별도의 적용 절차입니다. 실행 전에 [Spark 잡 안내](spark/README.md)와 [016 계획](../docs/changes/016-spark-gold-ml-ingestion/PLAN.md)을 확인하세요.
