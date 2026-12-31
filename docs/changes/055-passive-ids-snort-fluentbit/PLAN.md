# 패시브 IDS(Snort 3 + Fluent Bit) Kafka 수집 도입 — PLAN

- 위험도 R3 · 담당 조경호 · 상태 실운영 적용·검증 완료 ([REVIEW](REVIEW.md)) · 공유 전체(공용 `kafka-01` 토픽 추가)

## 1. 목적과 범위

- `naelonambul/saltation`의 패시브 IDS 수집 구조를 Enshora VM 표준(Docker 없는 Ubuntu 24.04 네이티브 + systemd)에 맞게 간결하게 도입한다.
- **`haproxy-01(.164)` 1대**에 설치해 백엔드 4개 FastAPI(`user:8000`, `admin:8100`, `video:8200`, `live:8000`)로 나가는 평문 HTTP 시그니처와 외부 인바운드 연결 로그를 `kafka-01`로 실시간 전송한다.
- 대상: `infra/security/` 설정, `infra/vm-bootstrap/19-ids-sensor.sh`, `bootstrap-vm.ps1`(`ids-sensor` 역할), `infra/kafka/create-topics.sh`(`security` 옵션).
- 제외: Spark 피처 집계, ONNX 추론기, Grafana/Admin 대시보드, HAProxy 설정 변경, 인라인 차단(IPS).

## 2. 동작 계약

- **Snort 3 (`snort3.service`)**: Ubuntu 24.04 기본 `apt`에 Snort 3가 없으므로 `libdaq` + `snort3` 공식 릴리스 태그를 `/usr/local`에 네이티브 빌드·설치한다(이미 설치 시 빌드 생략, 2 GB RAM OOM 방지용 임시 스왑 지원, 빌드 후 소스 정리).
- 기본 NIC를 자동 감지해 패시브(`afpacket`, `-z 1` 단일 스레드, 차단 없음, `MemoryMax=256M`)로 실행하며 `8000, 8100, 8200` 포트 대상 `alert http` 룰 4종(`ENSHORA_TEST_PROBE`, `ENSHORA_PATH_TRAVERSAL_PROBE`, `ENSHORA_SQLI_UNION_URI_PROBE`, `ENSHORA_SQLI_UNION_BODY_PROBE`)과 연결 요약(`*extractor_conn.json*`)을 `/var/log/snort/run-*`에 JSON 기록한다(민감 HTTP 헤더·URI·본문 제외).
- **Fluent Bit (`fluent-bit.service`)**: 공식 APT(`ubuntu/noble`)로 설치하고 `/var/log/snort/run-*/*alert_json.txt`, `*extractor_conn.json*`을 tail(오프셋 DB 유지)해 `sensor`·`log_type`(`alert`|`conn`)을 붙여 Kafka `enshora.security.network.v1`(기본 `192.168.0.180:9092`)로 발행한다.
- **Kafka 토픽**: `create-topics.sh security`로 `enshora.security.network.v1`(partitions=2, `cleanup.policy=delete`, 보관 7일)을 생성한다.

## 3. 설치 · 사전 검증 · 롤백

1. `ssh mini` → `ssh win`(`WIN-CKH`)의 격리 테스트 VM(`test-kafka` `.180`, `test-haproxy` `.164`)에서 토픽 생성 → `19-ids-sensor.sh` 실행 → 프로브 전송(`/snort-test`, `../`, `UNION SELECT`) → Kafka 메시지 수신을 먼저 검증한다.
2. 검증 통과 후 실운영 `haproxy-01` 적용 절차를 `REVIEW.md`에 남긴다.
- **호환성**: 기존 HAProxy 설정·FastAPI·DB·Debezium·Admin 워커와 토픽을 수정하지 않으며, 패시브 감시만 수행한다.
- **롤백**: `systemctl disable --now fluent-bit snort3` 후 `/etc/snort`, `/etc/fluent-bit`, `/var/log/snort` 제거(기존 서비스·DB 무영향).

## 4. 인수 조건과 검증

- AC-01. `bash -n`으로 신규·수정 셸 스크립트 문법 오류가 없다.
- AC-02. `WIN-CKH`의 `test-haproxy`에서 `snort3.service`와 `fluent-bit.service`가 모두 `active`이고, 프로브 요청 시 `alert_json.txt`·`extractor_conn.json`이 생성된다.
- AC-03. `test-kafka`의 `enshora.security.network.v1` 토픽에서 `sensor`, `log_type`(`alert`|`conn`), Snort 필드가 담긴 JSON 메시지 수신이 확인되고, 기존 `test-haproxy` 라우팅 응답에 영향이 없다.
