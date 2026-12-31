# Enshora Grafana 대시보드

공유 Grafana(`http://192.168.0.251:3000`, `team02` 폴더)에 배포된 4계층 MLOps 모니터링 대시보드 JSON 백업입니다.

| 파일 | 대시보드 이름 | UID | 주요 범위 |
| --- | --- | --- | --- |
| [01-service-slo-red.json](dashboards/01-service-slo-red.json) | `1. Service & SLO (RED)` | `enshora-overview` | 외부 HTTPS, HAProxy RPS·응답코드, FastAPI Blue/Green 6개 슬롯, SSL, VM 15대 상태 |
| [02-data-mlops-pipeline.json](dashboards/02-data-mlops-pipeline.json) | `2. Data & MLOps Pipeline` | `enshora-data-pipeline` | Gold/Silver 데이터 신선도, Kafka Lag·유입, Kafka Connect, Spark/YARN, HDFS 블록·용량 |
| [03-datastore.json](dashboards/03-datastore.json) | `3. Datastore (MariaDB · ES · MongoDB)` | `enshora-datastore` | MariaDB QPS·커넥션·Slow Query, ES 샤드·문서·Heap, MongoDB 상태, 노드 디스크/CPU/메모리 |
| [04-host-deep-dive-use.json](dashboards/04-host-deep-dive-use.json) | `4. Host Deep-Dive (USE)` | `enshora-node-detail` | 전체 통합(`All`) 또는 선택한 서버의 CPU·메모리·디스크 I/O·네트워크·Load·OOM 상세 |
| [05-cluster-overview-all-hosts.json](dashboards/05-cluster-overview-all-hosts.json) | `5. Cluster Overview (All Hosts)` | `enshora-cluster-overview` | 전체 15대(또는 역할별) 통합 CPU·메모리·디스크·네트워크 사용량 및 호스트별 비교(클릭 시 4번 대시보드 이동) |
| [05-passive-ids-security.json](dashboards/05-passive-ids-security.json) | `5. Passive IDS & Security Pipeline` | `enshora-passive-ids` | 패시브 IDS(Snort 3·Fluent Bit) 수집률·전송 오류, Kafka 보안 토픽, 메달리온 신선도, HAProxy 4xx/5xx 상관관계, `haproxy-01` USE |

## 복원 / 가져오기 방법

1. Grafana 좌측 메뉴 **Dashboards → New → Import**로 이동합니다.
2. `dashboards/*.json` 파일을 업로드하고 폴더를 `team02`로 지정한 뒤 저장합니다.
3. 기본 데이터소스 UID는 공유 서버의 `prometheus`(`bg7hzghzaibcwd`)를 사용합니다.
