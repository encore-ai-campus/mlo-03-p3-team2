# Enshora Prometheus 타깃

공유 Prometheus(`192.168.0.251:9090`)에 등록할 Team 02의 타깃 목록입니다.

| 파일 | 수집 대상 | 서버 배치 경로 |
| --- | --- | --- |
| [enshora-hosts.json](enshora-hosts.json) | Linux VM 15대(`:9100`)의 Node Exporter | `/etc/prometheus/targets/team02/enshora-hosts.json` |
| [enshora-api-health.json](enshora-api-health.json) | `admin.enshora.kro.kr` 외부 HTTPS 헬스체크 (공용 `web` 대시보드에 서비스·관리자 프론트만 표시되도록 내부 슬롯 제외) | `/etc/prometheus/targets/team02/enshora-api-health.json` |
| [enshora-service-exporters.json](enshora-service-exporters.json) | HAProxy(`:9101`), MariaDB(`:9104`), Elasticsearch(`:9114`), MongoDB(`:9216`) | `/etc/prometheus/targets/team02/enshora-service-exporters.json` |
| [enshora-pipeline-exporters.json](enshora-pipeline-exporters.json) | Kafka(`:9308`), HDFS·YARN·Spark History·Kafka Connect(`:9105`) | `/etc/prometheus/targets/team02/enshora-pipeline-exporters.json` |
| [enshora-security-exporters.json](enshora-security-exporters.json) | 패시브 IDS Fluent Bit(`haproxy-01:2020/api/v1/metrics/prometheus`) | `/etc/prometheus/targets/team02/enshora-security-exporters.json` |
| [enshora-minio-health.json](enshora-minio-health.json) | MinIO `.161`·`.162` 생존·쓰기/읽기 쿼럼 Blackbox 프로브(`scope="minio_health"`) | `/etc/prometheus/targets/team02/enshora-minio-health.json` |

위 JSON을 `/etc/prometheus/targets/team02/` 바로 아래에 둡니다. 기존 `team02` 작업이 `*.json`을 자동으로 읽습니다. 웹 헬스체크 타깃은 공유 서버의 Blackbox Exporter(`127.0.0.1:9115`)에 `/probe`를 요청합니다. `__param_target`에 실제 헬스체크 URL을, `__param_module`에 `http_2xx`를 지정합니다. 내부 FastAPI Blue·Green 6개 슬롯 상태는 공용 `web` 대시보드 오염을 막기 위해 Blackbox 대신 HAProxy Exporter(`:9101`)의 `haproxy_server_status`·`haproxy_server_check_duration_seconds`로 수집합니다.

## 등록 후 확인

- Linux VM에 Node Exporter를 설치·설정할 때는 [infra/vm-bootstrap](../../vm-bootstrap/README.md)의 `node-exporter` 역할(`16-node-exporter.sh`)을 사용합니다.
- [Prometheus Targets](http://192.168.0.251:9090/targets)의 `team02` 작업에서 Linux VM 15대, Exporter, 그리고 `https://admin.enshora.kro.kr/` 웹 헬스체크를 확인합니다.
- 서버의 실제 메트릭 수집은 `up{job="team02",os="linux"}`로 확인합니다. 각 VM의 Node Exporter가 실행 중이고 공유 서버에서 `/metrics`에 접근할 수 있어야 합니다.
- 외부 관리자 웹 응답은 `probe_success{job="team02",scope="web_health"}`로, 내부 FastAPI 6개 슬롯 상태는 `haproxy_server_status{team="team02",proxy=~"(backend|admin|video)_(blue|green)",state="UP"}`로 확인합니다.

서버 목록은 [팀 인프라 배치 현황](../../../docs/08-infra-hardware.md)을 기준으로 합니다.
