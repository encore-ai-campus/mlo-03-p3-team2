# Enshora Prometheus 타깃

공유 Prometheus(`192.168.0.251:9090`)에 등록할 Team 02의 타깃 목록입니다.

| 파일 | 수집 대상 | 서버 배치 경로 |
| --- | --- | --- |
| [enshora-hosts.json](enshora-hosts.json) | Linux VM 15대(`:9100`)의 Node Exporter | `/etc/prometheus/targets/team02/enshora-hosts.json` |
| [enshora-api-health.json](enshora-api-health.json) | FastAPI Blue·Green의 User `:8000`, Admin `:8100`, Video `:8200` 헬스체크 6개 | `/etc/prometheus/targets/team02/blackbox/enshora-api-health.json` |

## 등록 후 확인

- Linux VM에 Node Exporter를 설치·설정할 때는 [infra/vm-bootstrap](../../vm-bootstrap/README.md)의 `node-exporter` 역할(`install/16-node-exporter.sh` → `configure/16-node-exporter.sh`)을 사용합니다.
- 서버 타깃은 Exporter 설치 및 공유 서버에서의 `/metrics` 접근 확인 후 배치합니다. 기존 `team02` 작업이 `/etc/prometheus/targets/team02/*.json`을 탐색합니다. [Prometheus Targets](http://192.168.0.251:9090/targets) 또는 `up{job="team02"}`에서 수집 상태를 확인합니다.
- API 타깃은 기존 `blackbox-http-check` 작업이 하위 폴더를 탐색하도록 아래 설정을 추가한 뒤 수집합니다. 공유 설정의 검증과 반영은 운영 담당자가 진행합니다.

  ```yaml
  file_sd_configs:
    - files:
        - /etc/prometheus/targets/team02/blackbox/*.json
  ```

- `probe_success{job="blackbox-http-check",team="team02",scope="slot_health"}`에서 API 응답 상태를 확인합니다. `service`, `slot`, `api_port` 라벨로 각 타깃을 구분합니다.

서버 목록은 [팀 인프라 배치 현황](../../../docs/08-infra-hardware.md)을 기준으로 합니다.
