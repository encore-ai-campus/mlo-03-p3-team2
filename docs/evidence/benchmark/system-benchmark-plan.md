# Enshora 전체 시스템 벤치마크 마스터 플랜

> 기준일: `2026-12-29` · 기준 문서: [INTENT.md](../../../INTENT.md) · [SPEC.md](../../../SPEC.md) · [PLAN.md](../../../PLAN.md) · [팀 인프라 하드웨어 현황](../../08-infra-hardware.md)

Enshora `v2` 전체 시스템의 성능 한계와 병목 지점을 실측하기 위한 2단계 벤치마크 계획입니다.

---

## 1. 기본 전략: 2단계 실행 (5950X 최저 스펙 출발 → 실 배포 대조)

1. **Phase A — 5950X(16C/32T · 64GB) 클린 환경 · Bottom-Up 스케일업**
   - 게이트웨이(`haproxy-01`)와 데이터 레이크 마스터/게이트웨이(`master-01`, `gw-01`)만 미리 여유 스펙을 두고, 나머지 서비스 VM은 **EC2 `t3.small`급(1 vCPU / 2 GB) 최저 스펙**으로 출발합니다.
   - 고정 부하를 걸고 Prometheus(`node-exporter`)로 **1순위 병목 노드**를 식별한 뒤, **병목 노드만 한 단계씩 스케일업**하며 개선 폭을 기록합니다.
   - 부하 스크립트 버그·코드/쿼리 병목을 실서버 영향 없이 먼저 제거하고, 애플리케이션 순수 상한선과 최적 스펙을 도출합니다.
2. **Phase B — 실 배포 환경 (`192.168.0.0/24`) 최종 검증**
   - Phase A에서 확정된 **동일 스크립트·동일 시드 데이터 건수**로 실 배포 환경에서 재측정합니다.
   - 로컬 루프백에서 재현되지 않는 **1GbE 대역폭 포화점(Video/MinIO)**, **멀티 호스트 VM 네트워크/CDC 지연**, **Jenkins Blue/Green 무중단 배포 중 5xx 0건**을 최종 검증합니다.

---

## 2. 실 배포 스펙 vs 5950X Step 0 출발 스펙

실 배포 스펙은 [팀 인프라 하드웨어 현황](../../08-infra-hardware.md) 기준이며, 5950X(64GB)에서는 **모니터링 + 부하 생성기**를 호스트(또는 별도 경량 VM)에 분리해 SUT(측정 대상) 간섭을 배제합니다.

| 구분 | VM 이름 | 실배포 IP | 실배포 스펙 | 5950X Step 0 (출발) | 단계별 증설 후보 | 비고 |
| --- | --- | :---: | :---: | :---: | :---: | --- |
| **미리 여유 확보** | `haproxy-01` | `.164` | 2C / 2GB | **2C / 2GB** | 필요 시 4C / 2GB | 앞단 병목으로 뒤쪽 관측이 가려지지 않도록 유지 |
| | `gw-01` | `.181` | 2C / 2GB | **2C / 2GB** | — | 배치 테스트 시 기동 (Hive Metastore 포함) |
| | `master-01` | `.182` | 2C / 4GB | **2C / 4GB** | — | 배치 테스트 시 기동 (NN·RM·History·ZK 동거) |
| **최저 스펙 출발** | `nginx-01` | `.165` | 2C / 2GB | **1C / 2GB** | 2C / 2GB | `nginx-02`(`.166`)는 무중단 배포 테스트 시 추가 |
| | `fastapi-01` | `.167` | 2C / 4GB | **1C / 2GB** | 2C/2GB → 2C/4GB | `user:8000`·`admin:8100`·`video:8200` 동거, `fastapi-02`는 배포 테스트 시 추가 |
| | `mediamtx-01` | `.173` | 1C / 4GB | **1C / 2GB** | 2C/2GB → 2C/4GB | MediaMTX + `live:8000` (WebSocket 단일 워커) |
| | `db-01` | `.169` | 2C / 4GB | **1C / 2GB** | 2C/4GB → 4C/4GB | `innodb_buffer_pool_size` 512M~1G로 시작 |
| | `mongo-01` | `.172` | 1C / 2GB | **1C / 2GB** | 2C / 2GB | WiredTiger 캐시 제한 확인 |
| | `worker-01~03` | `.183~.185` | 각 2C / 3GB | **각 1C / 2GB** | 각 2C / 3~4GB | 배치(Hadoop/Spark) 테스트 시 기동 |
| **JVM 최소 기동선** | `es-01` | `.170` | 2C / 4GB | **1C / 3~4GB** | 2C / 4GB | ES 9.6 + Nori 최소 힙(1~1.5GB) + OS 캐시 확보 |
| | `kafka-01` | `.180` | 4C / 4GB | **2C / 4GB** | 4C / 4GB | KRaft + Debezium/Sink Connect + Kafbat UI 3개 JVM 동거 |

- **5950X RAM 예산 합계**:
  - **온라인 핵심 8대** (`haproxy-01`, `nginx-01`, `fastapi-01`, `mediamtx-01`, `db-01`, `es-01`, `mongo-01`, `kafka-01`): **약 11 vCPU / 21 GB**
  - **무중단 배포 추가 2대** (`nginx-02`, `fastapi-02`): `+2 vCPU / +4 GB` (합계 25 GB)
  - **데이터 레이크 5대** (`gw-01`, `master-01`, `worker-01~03`): `+7 vCPU / +12 GB` (전체 동시 기동 시에도 약 37 GB → 64 GB 호스트에서 여유 25 GB+ 확보)

---

## 3. 담당 영역별 벤치마크 시나리오

### ① 총괄 · 인프라 · 영상 (`조경호`) — `backend/video/`, `infra/`, 파이프라인
- **기존 완료**: MinIO USB 3.0 1GbE 처리량 ([2026-12-29-minio-usb3-1gbe-throughput.md](2026-12-29-minio-usb3-1gbe-throughput.md))
- **신규 측정 항목**:
  1. **Video 메타데이터 API**: `GET /api/video/clips`, `/replays`, `/assets` 동시 조회 (RPS, P95, 에러율)
  2. **영상 스트리밍 대역폭 *(Phase B 필수)***: 동시 숏클립/다시보기 재생 시 MinIO + Nginx/HAProxy 1GbE 포화점
  3. **CDC · Sink 파이프라인 지연**: `db-01` 대량 쓰기(상품/주문/채팅) → Debezium → Kafka → MongoDB/ES Sink 반영 지연(P95) 및 Consumer Lag
  4. **무중단 배포 검증 *(Phase B 필수)***: 50~100 RPS 부하 인가 상태에서 Jenkins Blue/Green 전환 및 롤백 시 **HTTP 5xx 0건** 및 전환 소요 시간

### ② 서비스 백엔드 (`전희정`) — `backend/user/`, 크롤러 API
- **기존 완료**: 상품 검색 API ([api-benchmark.md](../search/api-benchmark.md)), v1 상품 상세 팬아웃 ([benchmark.md](../product-detail-fanout/benchmark.md))
- **신규 측정 항목**:
  1. **커머스 쓰기 흐름 (`v2`)**: 로그인(JWT) → 장바구니 추가/수량 변경 → 주문 생성(`POST /api/orders`) 동시 부하 (TPS, P95, 에러율, MariaDB 락 경합)
  2. **조회 API 기준선 (`v2`)**: `enshora_user` 전환 후 상품 목록/상세·카탈로그 커서 페이지네이션(`after_id`) RPS·P95
  3. **크롤러 내부 API (`:8443`)**: 상품 적재·이미지 갱신 배치 실행 중 일반 쇼핑 조회 병행 시 응답 지연 영향도

### ③ 라이브 백엔드 (`이세훈`) — `backend/live/`, MediaMTX
- **기존 완료**: WebRTC P2P vs MediaMTX 송출 비교 ([benchmark.md](../live-stream/benchmark.md))
- **신규 측정 항목**:
  1. **WebSocket 실시간 채팅**: 단일 방송 동시 접속자 단계 증가(50 → 100 → 300명+) + 초당 발신 부하 시 단일 워커 한계, 브로드캐스트 지연(P50/P95/P99), 메시지 드랍률
  2. **좋아요 · 채팅 REST 쓰기**: `POST /api/live/broadcasts/{route_key}/likes` 및 REST 채팅 폭주 시 RPS·P95·DB 부하
  3. **방송 조회 · 스튜디오 제어**: 방송 목록/상세 동시 조회 P95 및 스튜디오 세션 시작/종료 동시 요청 정합성(409 처리)

### ④ 기획 · 프론트엔드 · 어드민 (`이자연`) — `frontend/`, `backend/admin/`
- **신규 측정 항목**:
  1. **관리자 대시보드 E2E 지연**: `user` 주문 + `live` 채팅/좋아요 발생 → Kafka → `admin` worker projection → `GET /api/admin/dashboard` 반영까지 **5초 이내 달성 여부** ([INTENT.md](../../../INTENT.md) 성공 기준) 및 구간별 지연 분해
  2. **관리자 목록 API**: `/api/admin/products`, `/broadcasts`, `/orders` 커서 조회 RPS·P95
  3. **프론트엔드 체감 성능**: 주요 화면(홈·상품 상세·방송 시청) Core Web Vitals (LCP, INP, CLS), 빌드 번들 크기, 실시간 채팅 폭주 시 브라우저 FPS 및 메모리 추이

---

## 4. Prometheus + Grafana 관측 구성 (`scrape_interval: 5s`, 기존 VM 활용)

- **설정 파일**: [prometheus.local.yml](../../../tests/load/monitoring/prometheus.local.yml) · [enshora-benchmark-dashboard.json](../../../tests/load/monitoring/enshora-benchmark-dashboard.json)
- **기존 모니터링 VM 적용 방법**:
  1. 기존 Prometheus VM에 `prometheus.local.yml`을 반영(또는 `scrape_interval: 5s`와 타깃 IP만 병합)한 뒤 `sudo systemctl reload prometheus`
  2. 기존 Grafana UI (`Dashboards → Import`)에서 `enshora-benchmark-dashboard.json`을 그대로 임포트 (VM별 CPU/메모리/Swap/Disk I/O/네트워크 6개 패널)
- 기존 [infra/monitoring/prometheus/enshora-hosts.json](../../../infra/monitoring/prometheus/enshora-hosts.json)와 동일한 `node-exporter` (`:9100`) 타깃 구조를 사용하되, 짧은 부하 구간(1~3분)의 피크를 놓치지 않도록 **수집 주기를 `5s`**로 설정합니다.
- **단계별 병목 판별 핵심 PromQL**:
  - CPU 사용률(%): `100 - (avg by (host) (rate(node_cpu_seconds_total{mode="idle"}[30s])) * 100)`
  - 메모리 사용률(%): `(1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes) * 100`
  - 스왑 발생 여부: `node_memory_SwapTotal_bytes - node_memory_SwapFree_bytes`
  - 디스크 I/O 대기(%): `rate(node_disk_io_time_seconds_total[30s]) * 100`
  - 네트워크 송수신(Mbps): `rate(node_network_receive_bytes_total{device!="lo"}[30s]) * 8 / 1e6`
- **선택 추가 Exporter (병목 정밀 진단 시)**:
  - `haproxy-01`: 내장 Prometheus `/metrics` (백엔드별 큐 대기·5xx·동시 세션)
  - `db-01`: `mysqld_exporter` (커넥션 수, InnoDB Buffer Pool 적중률, Row Lock 대기)
  - `kafka-01`: Consumer Group Lag (`kafka-consumer-groups.sh` 주기 로깅 또는 exporter)

---

## 4.1. 영역별 부하 스크립트 실행 예시 (`tests/load/`)

| 담당 영역 | 스크립트 | 실행 예시 |
| --- | --- | --- |
| **서비스 백엔드 (`user`)** | [user_commerce.py](../../../tests/load/user_commerce.py) | `locust -f tests/load/user_commerce.py --host http://<TARGET> --headless -u 30 -r 5 -t 2m` |
| **영상 백엔드 (`video`)** | [video_api.py](../../../tests/load/video_api.py) | `locust -f tests/load/video_api.py --host http://<TARGET> --headless -u 30 -r 5 -t 2m` |
| **라이브 백엔드 (`live`)** | [live_chat_ws.py](../../../tests/load/live_chat_ws.py) | `$env:ENSHORA_USER_TOKEN="<JWT>"; python tests/load/live_chat_ws.py --live-url http://<LIVE> --route-key <KEY> --viewers 50 --messages 30 --likes 20 --csv out.csv` |
| **어드민 대시보드 (`admin`)** | [admin_e2e_latency.py](../../../tests/load/admin_e2e_latency.py) | `$env:ENSHORA_USER_TOKEN="<JWT>"; $env:ENSHORA_ADMIN_TOKEN="<JWT>"; python tests/load/admin_e2e_latency.py --live-url http://<LIVE> --admin-url http://<ADMIN> --route-key <KEY> --rounds 10 --csv out.csv` |

> 참고: `locust`는 현재 파이썬 환경에 미설치 상태이므로 실행 전 `python -m pip install locust`가 필요합니다. `live_chat_ws.py`·`admin_e2e_latency.py`용 `websockets`·`httpx`는 이미 설치되어 있습니다.

---

## 5. 단계별 스케일업 실행 루프 & 기록 양식

각 회차는 **동일한 시드 데이터 건수 + 동일한 부하 조건(예: 30초 워밍업 + 2분 본 측정)**으로 3회 반복해 중앙값을 기록합니다.

1. **Step 0 (Baseline)**: 최저 스펙으로 시나리오 실행 → Prometheus에서 가장 먼저 포화(CPU ≥ 85%, RAM ≥ 90%, Swap > 0, 또는 Disk I/O 포화)되는 **1순위 병목 노드** 식별
2. **Step 1~N (단일 변수 스케일업)**: 병목 노드 **1곳만** 스펙 상향(또는 설정 튜닝) → 동일 부하 재실행 → 개선 폭 및 다음 병목 노드 기록
3. **완료 후 정리**: 각 주제의 상세 결과·원본 CSV·Grafana 캡처는 `docs/evidence/<주제>/`에 저장하고 [docs/05-load-tests.md](../../05-load-tests.md) 요약 표에 연결합니다.

### 단계별 기록표 템플릿

| 단계 | 변경 대상 (Before → After) | RPS / TPS | P50 (ms) | P95 (ms) | P99 (ms) | 에러율 (%) | 1순위 병목 노드 · 지표 |
| :---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Step 0 | 기준선 (최저 스펙) | | | | | | |
| Step 1 | 예: `db-01` 1C/2G → 2C/4G | | | | | | |
| Step 2 | 예: `fastapi-01` 1C/2G → 2C/4G | | | | | | |
| Phase B | 실 배포 환경 (`192.168.0.0/24`) | | | | | | |

---

## 6. Step 0 1차 실측 결과 (2026-12-29~30, 5950X `WIN-CKH`, 성능업 전)

- **환경**: `WIN-CKH` VMware Workstation NAT(`192.168.0.0/24`, GW `192.168.0.2`), 온라인 12대 전체 Prometheus + Grafana (`192.168.0.251:9090` / `:3000`, `scrape_interval: 5s`) 연동, `test-db` 시드 `002_demo_seed.sql` 적재(카테고리 10 / 채널 15 / 상품 63)

### 6.1. 담당 영역별(섹션별) 1차 병목 측정

| 담당자 (이슈) | 시나리오 | 처리량 / 실패율 | 지연 (P50 / P95 / P99) | Prometheus 핵심 지표 | 1차 병목 판정 |
| --- | --- | --- | --- | --- | --- |
| **전희정** ([#235](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/235)) | 상품 검색 단독 (`100 VU, 45s`) | `48.3 RPS`, 실패 `0%` (`2,126 reqs`) | `6` / `73` / `230 ms` | `fastapi-01` CPU `22.8%`, **`es` Mem `82.5%`** | 검색 양호, ES 메모리 주의 |
| **전희정** ([#235](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/235)) | 커머스 전체 흐름 (`50 VU, 45s`) | `78.9 RPS`, 실패 `0.06%` (타임아웃 2건) | 전체 `10` / `350` / **`8,200 ms`**<br>signup/login P50 **`7.5~7.6s`**<br>products P95 **`1.9s`** / P99 **`5.5s`** | **`fastapi-01` CPU `100.0%` (Load1 `5.90`)**, `db` CPU `28.3%` | **인증(`bcrypt`) CPU 100% 포화 → 상품 조회 연쇄 지연** |
| **이세훈** ([#236](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/236)) | 라이브 좋아요 버스트 (`route_key=303`) | MariaDB 행 락 17초+ 대기, DB 의존 API 타임아웃 | `/api/products`·`/chat` 4s+, `/signup` 10s+ 타임아웃 | `fastapi-01` CPU `13.5%`, DB 커넥션 **18개 점유** | **Hot-Row 락(`ON DUPLICATE KEY UPDATE`) → 풀 고갈·전체 API 마비** |
| **이자연** ([#237](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/237)) | HAProxy HTTPS → Nginx SPA (`100 conc, 2,000 reqs`) | `191.2 RPS`, 실패 `0%` (직접 HTTP `202.1 RPS`) | `279` / **`1,795`** / **`3,331 ms`** | `haproxy` CPU `10.2%`, `nginx-01` CPU `10.2%` | CPU 여유 대비 Tail Latency 높음 (`admin` `:8100` 미배포) |
| **조경호** ([#238](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/238)) | HAProxy HTTPS → FastAPI API (`60 conc, 600 reqs`) | `298.4 RPS`, 실패 `0%` | `169` / `370.5` / `466.2 ms` | `haproxy` CPU `10.2%`, `fastapi-01` CPU `54.3%` | TLS 오버헤드 양호(`~5.4%`), **DB 풀 고갈 시 `/health` 200 맹점** (`video` `:8200` 미배포) |

### 6.2. 단일 데이터 · 스토리지 VM 단독 측정

| VM (IP / 스펙) | 단독 측정 결과 | 자원 / Prometheus 스냅샷 | 1차 판정 |
| --- | --- | --- | --- |
| **`test-kafka`** (`.180`, 2C/4G, Kafka 4.4.0 KRaft, Heap 1G) | • Producer 256B `acks=1`: **`86,580 msg/s`** (`21.1 MB/s`, P95 `239ms`)<br>• Producer 256B `acks=all`: **`89,127 msg/s`** (`21.8 MB/s`, P95 `157ms`)<br>• Producer 1KB `acks=1`: **`43,113 msg/s`** (`42.1 MB/s`, P95 `816ms`)<br>• Consumer 50만건 Fetch: **`559,284 msg/s`** (`300.4 MB/s`, rebalance `3.67s`) | Peak CPU `59.6%`, Load1 `0.90`, Mem `45.6%`, Swap `0 MB`, Disk Util `7.8%` | **병목 없음** (대용량 시 `lz4` 압축 권장) |
| **`test-db`** (`.169`, 1C/2G, MariaDB 10.11.14) | • Read 20K (50 conc): **`14,164 QPS`** (`1.41s`)<br>• Write 15K (30 conc): **`12,469 QPS`** (`1.20s`)<br>• Mixed 2K (50 conc): **`4,454 QPS`** (`0.45s`)<br>• Hot-Row 1행 경합 (30×10): **`144 TPS`** (`2.08s`, 86배 급감) | Peak CPU `31.0%`, Mem `25.5%`, Swap `0 MB`, Disk Util `3.8%` | 단독 성능 양호, **`innodb_buffer_pool_size=128MB` 기본값** 상향 권장 |
| **`test-minio`** (`.161`, 1C/2G, 20GB `/mnt/data-01`) | • S3 PUT `10MB×10`: **`190.0 MB/s`** (P50 `53ms` / P95 `68ms`)<br>• S3 GET `10MB×10`: **`767.7 MB/s`** (P50 `10ms` / P95 `20ms`)<br>• Raw 디스크 `fdatasync` 256MB: **`153 MB/s`** | Mem `21.5%`, Swap `0 MB`, `/mnt/data-01` `19G` 여유 | **병목 없음** (1GbE 한계 ~115 MB/s 상회) |
| **`test-es`** (`.170`, 1C/4G, HTTPS+Auth) | • Raw 디스크 `fdatasync` 128MB: **`361 MB/s`** (쿼리 벤치는 인증 필요) | **Mem `3,282/3,867 MB` (`85.2%`)**, **Swap `469 MB` 사용 중** | **메모리 1차 병목** (유휴 시에도 스왑 발생) |
| **`test-mongo`** (`.172`, 1C/2G, Auth) | • Raw 디스크 `fdatasync` 128MB: **`587 MB/s`** (쿼리 벤치는 인증 필요) | Mem `532/1,919 MB` (`27.7%`), Swap `0 MB` | **자원 매우 여유** |
