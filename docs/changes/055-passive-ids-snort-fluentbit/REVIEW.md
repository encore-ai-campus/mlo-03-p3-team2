# 패시브 IDS(Snort 3 + Fluent Bit) Kafka 수집 도입 — REVIEW

- 위험도 R3 · 담당 조경호 · 검증일 2026-12-31 · 계획서 [PLAN.md](PLAN.md)

## 1. 구현 요약

- **Snort 3 설정 (`infra/security/snort/`)**: `snort.lua`(패시브 `afpacket`, `http_inspect`, `alert_json`, `extractor_conn.json`, 민감 HTTP 본문/헤더/URI 제외)와 `rules/local.rules`(API 포트 `8000, 8100, 8200` 대상 `alert http` 룰 4종: `sid:1000001`~`1000004`).
- **Fluent Bit 설정 (`infra/security/fluent-bit/fluent-bit.conf`)**: Snort 실행 폴더(`/var/log/snort/run-*/*alert_json.txt`, `*extractor_conn.json*`)을 tail해 `sensor`, `log_type`(`alert`|`conn`)을 추가하고 Kafka `enshora.security.network.v1`로 발행.
- **VM 부트스트랩 (`infra/vm-bootstrap/19-ids-sensor.sh`, `bootstrap-vm.ps1`)**: Docker 없이 Ubuntu 24.04에 LibDAQ `3.0.29` + Snort `3.13.3.0` 네이티브 빌드(2 GB RAM VM 임시 스왑 자동 생성·정리, 기설치 시 빌드 생략) 및 공식 APT `fluent-bit` 설치·기동. `-Role "ids-sensor"` 지원.
- **Kafka 토픽 (`infra/kafka/create-topics.sh`)**: `security` 옵션 추가 (`enshora.security.network.v1`, partitions=2, delete 7일).

## 2. 정적 및 격리 테스트 검증 (`WIN-CKH`: `test-kafka` · `test-haproxy`)

- **정적 검증**: `bash -n infra/vm-bootstrap/19-ids-sensor.sh` · `infra/kafka/create-topics.sh` 통과, `bootstrap-vm.ps1` PowerShell 파서 오류 0건, LF 줄바꿈 및 `git diff --check` 통과.
- **토픽 생성 (`test-kafka`, `.180`)**: `bash create-topics.sh security`로 `enshora.security.network.v1` 생성 확인.
- **설치 및 멱등성 (`test-haproxy`, `.164`, Ubuntu 24.04.4, 2 vCPU / 2 GB RAM)**:
  - 1차 실행: LibDAQ `3.0.29` + Snort `3.13.3.0` 빌드(약 16분, OOM 없음) + Fluent Bit `5.2.2` 설치 후 `snort3`·`fluent-bit` 모두 `active`.
  - 2차 재실행: Snort 빌드 자동 생략 후 수 초 내 설정 갱신·재기동 성공.
- **실측에서 발견·수정한 3가지 항목**:
  1. Snort `file_connector`가 CWD 기준으로 기록하므로 `snort3-run.sh`에 `cd "${RUN_DIR}"` 추가.
  2. 멀티코어 환경에서 `-z 0` 사용 시 동일 패킷이 스레드별 파일(`0_alert_json.txt`, `1_alert_json.txt`)에 중복 기록되므로 `-z 1` 단일 패킷 스레드 및 Fluent Bit glob(`*alert_json.txt`, `*extractor_conn.json*`) 적용.
  3. Snort 3 `http_inspect` 환경에서 `GET` URI 프로브가 누락되지 않도록 `alert http` + `http_raw_uri`/`http_uri`/`http_client_body` sticky buffer 적용.
- **최종 E2E 프로브 검증**:
  - `GET /api/health`(200) 정상 유지, 테스트 프로브 4종(`/api/snort-test`, `?q=../etc/passwd`, `?q=1%20UNION%20SELECT%201`, `POST` body `1 UNION SELECT 1`) 전송 시 `alert_json.txt`에 중복 없이 4건 기록.
  - `test-kafka`의 `enshora.security.network.v1`에서 `sid:1000001`~`1000004` (`log_type: "alert"`, `sensor: "haproxy-01"`) 4건 전부 및 `log_type: "conn"` 연결 로그(907건) 수신 확인.

## 3. 실운영 적용 및 검증 (`kafka-01` · `haproxy-01`)

- **토픽 생성 (`kafka-01`, `.180`)**: `bash create-topics.sh security`로 `enshora.security.network.v1` 생성 완료.
- **센서 설치 (`haproxy-01`, `.164`, Ubuntu 24.04.5, 2 vCPU / 2 GB RAM, NIC `ens192`)**: `19-ids-sensor.sh` 실행 완료(LibDAQ `3.0.29` + Snort `3.13.3.0` + Fluent Bit `5.2.2`, `haproxy`·`snort3`·`fluent-bit` 모두 `active`, 빌드 중 스왑 사용 0 MB).
- **실운영 E2E 프로브 확인**:
  - 기존 `/api/health`(200) 정상 유지, 읽기 전용/비인증 프로브 4종 전송(`/api/snort-test` 404, `?q=../etc/passwd` 200, `?q=1%20UNION%20SELECT%201` 200, `POST /api/products` 401).
  - `kafka-01`의 `enshora.security.network.v1`에서 `sid:1000001`~`1000004`(`log_type: "alert"`, `sensor: "haproxy-01"`) 4건 중복 없이 수신, `log_type: "conn"` 179건(`.167:8000`·`:8200`, `.168:8000`, `.173:8000` 전 백엔드 포함) 수신 확인.
- **후속 작업**: Spark 1분 피처 집계, ONNX 추론기, Grafana 보안 대시보드 연동은 별도 작업으로 진행.
