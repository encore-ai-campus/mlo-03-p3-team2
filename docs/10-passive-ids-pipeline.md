# 패시브 IDS(Snort 3 + Fluent Bit) Kafka 수집 파이프라인 도입 가이드

> 기준일: `2026-12-31` · 대상: `haproxy-01` (`192.168.0.164`) · `kafka-01` (`192.168.0.180`) · `gw-01` (`192.168.0.181`) · 변경 문서: [055](changes/055-passive-ids-snort-fluentbit/REVIEW.md) · [062](changes/062-security-medallion-pipeline/REVIEW.md) · [065](changes/065-admin-security-tab/REVIEW.md)

`naelonambul/saltation`의 패시브 네트워크 침입탐지(IDS) 수집 구조를 Enshora 온프레미스 VM 표준(Docker 없는 Ubuntu 24.04 네이티브 + systemd)에 맞게 도입하고, 격리 테스트 환경(`WIN-CKH`) 검증을 거쳐 실운영 `haproxy-01` → `kafka-01`까지 적용한 설계·절차·실측 부하를 정리한 문서입니다.

---

## 1. 도입 배경 및 범위

### 왜 IDS 수집부터 도입했는가
- **기존 인프라와 높은 정합성**: Enshora는 이미 Kafka 4.4.0(KRaft), Spark 4.1.4(HDFS/YARN), Elasticsearch 9.6, Prometheus/Grafana를 운영 중이어서 별도 DB나 새 플랫폼 없이 패시브 IDS 수집 파이프라인을 바로 붙일 수 있습니다.
- **서비스 코드 무침투**: FDS(이상거래 탐지)는 인증 실패·결제 시도 텔레메트리 추가와 도메인별 라벨 설계가 선행되어야 하지만, 패시브 IDS는 기존 `user`·`admin`·`video`·`live` 백엔드 코드와 HAProxy 라우팅을 수정하지 않고 안전하게 도입할 수 있습니다.
- **단계적 검증 전략**: 1차로 **패시브 탐지(`alert`) + 연결 요약(`conn`) → Kafka 실시간 적재**까지 검증한 뒤, 추론기(ONNX)·Spark 피처 집계·대시보드는 후속 단계로 분리합니다.

### 현재 구현 현황 vs 남은 범위
- **1차 적용 완료 (`055`, PR #322)**: `haproxy-01` 네이티브 Snort 3 + Fluent Bit 설치, Kafka 토픽 `enshora.security.network.v1` 실시간 적재, `19-ids-sensor.sh`·`bootstrap-vm.ps1` 자동화 스크립트.
- **2차 적용 완료 (`062`, PR #359)**: Spark 4.1.4(YARN) 보안 메달리온 파이프라인(`bronze/security_bronze.py` → `silver/security_silver.py` → `gold/security_gold.py`, `script/submit_security.sh`) 구현 및 `gw-01` E2E 검증 완료([062 REVIEW](changes/062-security-medallion-pipeline/REVIEW.md)).
- **3차 프론트엔드 완료 (`065`, `feat/admin-security-tab`, 이슈 #364)**: 관리자 콘솔 7번째 **`보안`(`/security`)** 탭 UI(`AdminSecurityPage.vue` · `AdminSecurityPanel.vue` · `SecurityHourlyChart.vue`), `GET /api/admin/security/overview` 클라이언트(`security.js`), 단위 테스트(`136 passed`) 및 빌드 검증 완료([065 REVIEW](changes/065-admin-security-tab/REVIEW.md)).
- **4차 관제 모니터링 완료 (`065`, `feat/admin-security-tab`)**: `haproxy-01` Fluent Bit 네이티브 Prometheus 익스포터(`:2020/api/v1/metrics/prometheus`) 활성화, 공유 Prometheus(`192.168.0.251:9090`) 타깃 등록(`enshora-security-exporters.json`), 공유 Grafana(`team02` 폴더) **`6. Passive IDS & Security Pipeline`** 대시보드(14개 패널 + SOC/SRE 임계치 가이드선·운영 가이드라인) 실서버 배포 및 화면 검증 완료.
- **남은 연동 (`#361` · `#364`)**: `enshora_admin` DDL(`010_admin_security.sql`), `security_gold.py` JDBC 업서트 + `gw-01` 30분 오프셋 타이머(`*:10/30:00`), `backend/admin/security/` API 연결, 추후 `ai_ready/` ONNX 추론 워커 연동.

---

## 2. 아키텍처 및 주요 설계 결정

![Enshora 패시브 IDS → 메달리온 → 어드민 보안 관제 전체 흐름](images/enshora-ids-flow.png)

> 다이어그램 원본(수정용): [enshora-ids-flow.excalidraw](images/enshora-ids-flow.excalidraw) (실선 = 구현·적용 완료, 점선 = 백엔드·싱크 대기 `#364`)

### 핵심 설계 결정 3가지

1. **FastAPI 4개 서버 대신 `haproxy-01` 1대 단일 배치**
   - [haproxy.cfg](../infra/haproxy/haproxy.cfg) 기준 `user(:8000)`, `admin(:8100)`, `video(:8200)`(`fastapi-01/02`)과 `live(:8000)`(`mediamtx-01`) **4개 FastAPI 서비스 전체 트래픽이 `haproxy-01`에서 TLS 종단 후 평문 HTTP로 전달**됩니다.
   - 따라서 `haproxy-01`의 NIC(`ens192`) 1곳만 패시브 감시하면 Blue/Green 슬롯 전환과 무관하게 4개 FastAPI 전체의 HTTP 공격 시그니처와 외부 인바운드 연결 패턴을 동시에 수집할 수 있습니다.
2. **Docker 없는 Ubuntu 24.04 네이티브 설치**
   - Enshora VM들은 Docker 없이 systemd 기반 네이티브 서비스로 통일되어 있습니다.
   - Ubuntu 24.04 기본 `apt`에는 Snort 2.9만 있으므로, [19-ids-sensor.sh](../infra/vm-bootstrap/19-ids-sensor.sh)에서 공식 릴리스 태그(`libdaq 3.0.29`, `snort3 3.13.3.0`)를 `/usr/local`에 네이티브 빌드합니다. 2 GB RAM VM의 OOM을 막기 위해 빌드 중 임시 스왑(`2048 MiB`)을 자동 생성·정리하며, 이미 설치된 경우 재실행 시 빌드를 자동 생략합니다.
3. **Alloy + Loki 대신 Fluent Bit → Kafka 단일 경로**
   - Enshora에는 Loki가 없고 이미 Kafka Connect·Elasticsearch·Prometheus/Grafana가 구축되어 있으므로, 대상 VM에는 초경량 공식 APT 패키지인 **Fluent Bit**만 올려 `librdkafka`로 Kafka에 직접 발행합니다.

---

## 3. 구성 파일 및 이벤트 계약

### 저장소 파일 위치

| 파일 | 역할 |
| --- | --- |
| [infra/security/snort/snort.lua](../infra/security/snort/snort.lua) | 패시브 `afpacket` 캡처, `http_inspect`, `alert_json` 및 `extractor_conn.json` 출력 설정 |
| [infra/security/snort/rules/local.rules](../infra/security/snort/rules/local.rules) | FastAPI 백엔드 포트(`[8000,8100,8200]`) 대상 `alert http` 패시브 탐지 룰 4종 |
| [infra/security/fluent-bit/fluent-bit.conf](../infra/security/fluent-bit/fluent-bit.conf) | Snort JSON 2종 tail, `sensor`·`log_type` 태깅, Kafka gzip 전송 설정 스냅샷 |
| [infra/vm-bootstrap/19-ids-sensor.sh](../infra/vm-bootstrap/19-ids-sensor.sh) | Snort 3 네이티브 설치 + `snort3.service` + Fluent Bit 설치·검증 자동화 스크립트 |
| [infra/vm-bootstrap/bootstrap-vm.ps1](../infra/vm-bootstrap/bootstrap-vm.ps1) | `-Role "ids-sensor"` 역할 매핑 및 설정 스냅샷 전송 |
| [infra/kafka/create-topics.sh](../infra/kafka/create-topics.sh) | `security` 인자로 `enshora.security.network.v1` 토픽 생성 |
| [infra/monitoring/prometheus/enshora-security-exporters.json](../infra/monitoring/prometheus/enshora-security-exporters.json) | 공유 Prometheus(`192.168.0.251`) `team02` 작업용 Fluent Bit `:2020` 메트릭 타깃 |
| [infra/monitoring/grafana/dashboards/06-passive-ids-security.json](../infra/monitoring/grafana/dashboards/06-passive-ids-security.json) | Grafana `6. Passive IDS & Security Pipeline` 대시보드(14개 패널 + 임계치 가이드선 + 운영 가이드라인) |

### 패시브 탐지 룰 (`local.rules`)

| SID | 룰 이름 | 검사 버퍼 | 탐지 패턴 |
| :---: | --- | --- | --- |
| `1000001` | `ENSHORA_TEST_PROBE` | `http_raw_uri` | `/snort-test` |
| `1000002` | `ENSHORA_PATH_TRAVERSAL_PROBE` | `http_raw_uri` | `../` |
| `1000003` | `ENSHORA_SQLI_UNION_URI_PROBE` | `http_uri` (URL 디코딩 후) | `UNION SELECT` (대소문자 무시) |
| `1000004` | `ENSHORA_SQLI_UNION_BODY_PROBE` | `http_client_body` | `UNION SELECT` (대소문자 무시) |

> **개인정보·민감정보 보호**: `snort.lua`의 출력 필드에서 HTTP URI 원문, Authorization/Cookie 헤더, 요청·응답 본문을 의도적으로 제외했습니다. 또한 패시브 모드(`mode = 'passive'`)만 사용하므로 요청을 차단하거나 지연시키지 않습니다.

### Kafka 토픽 및 메시지 예시
- **토픽**: `enshora.security.network.v1` (`partitions=2`, `cleanup.policy=delete`, 보관 `7일`)
- **탐지 알림 (`log_type: "alert"`)**
```json
{"@timestamp":"2026-12-31T00:42:39.912233Z","timestamp":"12/31-00:42:39.908578","proto":"TCP","src_addr":"192.168.0.164","src_port":39020,"dst_addr":"192.168.0.168","dst_port":8000,"gid":1,"sid":1000001,"rev":1,"msg":"ENSHORA_TEST_PROBE","action":"allow","service":"http","sensor":"haproxy-01","log_type":"alert"}
```
- **연결 요약 (`log_type: "conn"`)**
```json
{"@timestamp":"2026-12-31T00:42:13.293233Z","ts":1798677726,"id.orig_h":"192.168.0.164","id.resp_h":"192.168.0.173","uid":3005701999,"id.orig_p":48226,"id.resp_p":8000,"duration":0,"orig_bytes":34,"resp_bytes":243,"proto":"TCP","service":"http","conn_state":"CLT_TCP_CLOSED SRV_TCP_TIME_WAIT","sensor":"haproxy-01","log_type":"conn"}
```

---

## 4. 설치 · 점검 · 롤백 절차

### 신규 설치 (운영 중인 VM 기준)
```bash
# 1) kafka-01 (192.168.0.180)에서 보안 토픽 생성
bash infra/kafka/create-topics.sh security

# 2) haproxy-01 (192.168.0.164)에서 패시브 IDS 센서 설치·기동
sudo bash infra/vm-bootstrap/19-ids-sensor.sh
```
- 새 VM 부트스트랩 시에는 Windows PowerShell에서 `.\infra\vm-bootstrap\bootstrap-vm.ps1 ... -Role "ids-sensor"`로 실행할 수 있습니다.
- 환경변수로 동작을 조정할 수 있습니다: `SNORT_IFACE`(기본 경로 NIC 자동 감지), `KAFKA_BOOTSTRAP_SERVERS`(기본 `192.168.0.180:9092`), `KAFKA_IDS_TOPIC`(기본 `enshora.security.network.v1`), `SENSOR_NAME`(기본 호스트명), `FORCE_SNORT_REBUILD`(기본 `false`).

### 동작 점검
```bash
# haproxy-01: 서비스 상태 및 프로브 시험
systemctl is-active haproxy snort3 fluent-bit
curl -ksS -o /dev/null -w "%{http_code}\n" "https://127.0.0.1/api/snort-test"

# kafka-01: 토픽 수신 확인 (또는 Kafbat UI http://192.168.0.180:8080)
/etc/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server 192.168.0.180:9092 \
  --topic enshora.security.network.v1 \
  --from-beginning --timeout-ms 5000
```

### 롤백 (즉시 원복)
기존 HAProxy·FastAPI·DB·Debezium 설정을 변경하지 않았으므로, 아래 명령만으로 서비스 영향 없이 원복됩니다.
```bash
sudo systemctl disable --now fluent-bit snort3
sudo rm -rf /etc/snort /etc/fluent-bit /var/log/snort /var/lib/fluent-bit /etc/systemd/system/snort3.service /usr/local/bin/snort3-run.sh
sudo systemctl daemon-reload
```

---

## 5. 사전 검증(`WIN-CKH`) 및 실운영 적용 결과

### 격리 검증에서 사전에 발견·수정한 3가지 이슈
`WIN-CKH`의 격리 복제 환경(`test-haproxy` `.164` · `test-kafka` `.180`)에서 먼저 검증하면서 아래 3가지 실환경 차이를 잡아 반영했습니다.

1. **`extractor` 출력 경로**: `file_connector`가 현재 작업 디렉터리(CWD) 기준으로 파일을 기록하므로 `/usr/local/bin/snort3-run.sh`에 `cd "${RUN_DIR}"` 추가.
2. **멀티코어 중복 캡처 및 파일명 패턴**: 2 vCPU에서 `-z 0` 사용 시 스레드별(`0_alert_json.txt`, `1_alert_json.txt`)로 동일 패킷이 2배 기록되어 `-z 1` 단일 패킷 스레드로 고정하고, Fluent Bit 경로를 `*alert_json.txt` · `*extractor_conn.json*`으로 보완.
3. **Snort 3 HTTP 버퍼 매칭**: `http_inspect` 활성 시 일반 `alert tcp` 룰이 `GET` URI를 놓치는 문제를 `alert http` + `http_raw_uri` / `http_uri` / `http_client_body` sticky buffer 룰로 해결.

### 실운영 검증 결과 (`2026-12-31`)
- `haproxy-01`(`ens192`, 2 vCPU / 2 GB RAM): LibDAQ `3.0.29` + Snort `3.13.3.0` + Fluent Bit `5.2.2` 설치 후 `haproxy` · `snort3` · `fluent-bit` 모두 `active`.
- `/api/health`(`200`) 정상 응답 유지, 읽기 전용/비인증 프로브 4종 전송 시 `kafka-01`의 `enshora.security.network.v1`에서 `sid:1000001`~`1000004` 4건이 중복 없이 수신되었고, 백엔드 전 구간(`.167:8000`·`:8200`, `.168:8000`, `.173:8000`) 연결 로그(`conn`) 실시간 적재를 확인했습니다.

---

## 6. 실운영 리소스 부하 실측 및 운영 유의사항

실운영 적용 직후 `haproxy-01`과 `kafka-01`에서 5~10초 구간 실측 결과입니다.

| 대상 / 프로세스 | CPU | RSS / cgroup 메모리 | 디스크 / 트래픽 |
| --- | :---: | :---: | --- |
| `haproxy-01` 전체 (2 vCPU / 1,967 MiB) | 유휴 **`98.9%`** (총 ~1.1% 사용) | 가용 **`1,420 MiB`** (스왑 `0`) | 루트 디스크 여유 `17 GB` |
| `snort3` | `4.6 ~ 4.8%` (1코어 기준) | RSS `176 MiB` / cgroup **`32.3 MiB`** | 바이너리 `261 MB`, 로그 3분간 `212 KB` |
| `fluent-bit` | `0.1%` | RSS `23.8 MiB` / cgroup **`6.7 MiB`** | 오프셋 DB `224 KB` |
| `haproxy` (비교 기준) | `0.8 ~ 1.9%` | RSS `51.6 MiB` / cgroup `54.0 MiB` | 정상 라우팅 유지 |
| `kafka-01` (`enshora.security.network.v1`) | 미미 | — | 평시 **`6.1 msg/s`**(헬스체크 포함), 3분간 `80 KB`(7일 보관 최대 ~400 MB 미만) |

- **장기 운영 유의사항**: Kafka 토픽은 7일 후 자동 정리되지만, `haproxy-01` 로컬 `/var/log/snort/run-*` 파일은 `snort3` 재기동 시에만 최근 5회분 외 이전 폴더를 삭제합니다(평시 일 약 ~95 MB 누적, 현재 여유 17 GB 기준 약 5~6개월 여유). 장기 상시 운영 시 주 1회 `systemctl restart snort3` 타이머를 추가하면 로컬 디스크도 일정 용량 이하로 유지됩니다.

---

## 7. 현재 진행 및 후속 확장 방향

1. **Admin DB 싱크 · API 연결 (`#361` · `#364`, 대기)**: `backend/admin/sql/010_admin_security.sql` 3개 테이블 추가, `pipeline/gold/security_gold.py` JDBC 업서트(`enshora-gold` CredentialProvider 재사용), `gw-01` 독립 30분 오프셋 타이머(`enshora-security-gold.timer`, `*:10/30:00`), `backend/admin/security/` `GET /api/admin/security/overview` 구현 시 이미 완성된 프론트엔드 `/security` 탭에 실데이터가 바로 연결됩니다.
2. **ONNX 추론 워커 (`ai_ready/`)**: 축적된 Silver/Gold 데이터로 이상 탐지 모델을 학습해 Python `onnxruntime` 워커로 실시간 이상 점수 계산.
3. **모니터링 확장**: Grafana 6번 대시보드(`enshora-passive-ids`) 운영 중이며, 추후 ONNX 추론 워커 도입 시 `/metrics`를 동일 대시보드에 추가하고 필요 시 `alert` 이벤트를 기존 `es-01`과 연동.
