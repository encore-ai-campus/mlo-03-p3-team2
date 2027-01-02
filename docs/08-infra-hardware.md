# 팀 인프라 하드웨어 현황 및 운용 제약 분석

> 기준일: `2027-01-03` (보유 장비 실측 · 제조사 공식 사양 보강) · 네트워크 환경: 사설 LAN (Bridged 고정 IP, 팀 할당 대역 `.161 ~ .200` 총 40개, 본 문서에서는 마지막 옥텟만 표기)

팀 프로젝트(Enshora)의 온프레미스 인프라 구성에 사용한 노트북 7대의 하드웨어 스펙, 하이브리드 CPU(P/E 코어)·네트워크·GPU 제약 사항, 그리고 노드별 VM 배치 현황을 정리한 문서입니다.

---

## 1. 전체 요약

| 구분 | 대수 | 모델 | CPU | RAM (대당) | 내장 GPU | 합계 (CPU / RAM) |
|---|---:|---|---|---|---|---|
| **고스펙 노트북** | 4대 | HP ProBook 450 15.6 inch G10 | Intel Core i5-1340P (12C: 4P+8E / 16T) | 32 GB | Intel Iris Xe Graphics (80 EU) | 48C (16P+32E) 64T / 128 GB |
| **저스펙 노트북 (구형 2대)** | 2대 | 삼성 300E5K / 300E5Q | Intel Core i5-5200U (2C / 4T) | 16 GB | Intel HD Graphics 5500 (24 EU) | 4C 8T / 32 GB |
| **저스펙 노트북 (+1대)** | 1대 | 삼성 300E5M / 300E5L | Intel Core i5-7200U (2C / 4T) | 16 GB | Intel HD Graphics 620 (24 EU) | 2C 4T / 16 GB |
| **총계** *(고스펙 4대 동일 사양 기준)* | **7대** | — | — | — | — | **54C 76T / 176 GB** |

---

## 2. 고스펙 노트북 (4대 · 동일 모델)

4대 모두 동일한 **HP ProBook 450 15.6 inch G10** 모델입니다. (`.8` 실측 기준)

| 노드 (IP 끝자리) | 담당 | 확인 방식 | 스토리지 | 비고 |
|---|---|---|---|---|
| `.8` | 경호 | 직접 실측 | 512 GB NVMe SSD | 데이터 워커(`worker-01`) · 검증 DB(`testdb-01`) VM 호스트 |
| `.20` | 세훈 | 동일 모델 기준 | 512 GB NVMe SSD | `mediamtx-01` · `gw-01` · `master-01` VM 호스트 |
| `.14` | 자연 | 동일 모델 기준 | 512 GB NVMe SSD | 개발·테스트 노드 · `worker-02` VM 호스트 |
| `.31` *(Wi-Fi `.21`)* | 희정 | 동일 모델 기준 | 512 GB NVMe SSD | 개발·테스트 노드 · `worker-03` VM 호스트 |

### 공통 하드웨어 사양 (`.8` 실측)

- **모델**: `HP ProBook 450 15.6 inch G10 Notebook PC`
- **CPU**: `13th Gen Intel(R) Core(TM) i5-1340P` (12코어: **P-코어 4개 / E-코어 8개**, 16스레드 — P-코어 HT 8T + E-코어 8T)
- **RAM**: `32 GB` (Windows 인식 `31.2 GB`)
- **내장 GPU**: `Intel(R) Iris(R) Xe Graphics` (13세대, 80 EU)
  - Intel Quick Sync Video(QSV): H.264 / HEVC(H.265) / VP9 하드웨어 인·디코드, AV1 디코드 지원
  - 경량 AI 추론: Windows 호스트에서 OpenVINO / ONNX Runtime DirectML 지원
- **디스크 (`.8` 기준)**: 물리 디스크 1개 — `SAMSUNG MZVL4512HBLU-00BH1` 512 GB NVMe (실표기 `476.9 GiB`)
- **USB 포트 (제조사 공식 사양, [HP QuickSpecs](https://www8.hp.com/h20195/V2/GetPDF.aspx/c08480165))**: 총 4개(전부 USB 3.x) — **USB Type-C 10 Gbps** (USB 3.2 Gen 2, PD·DP 1.4) 2개 + **USB Type-A 5 Gbps** (USB 3.2 Gen 1, 1개 충전 지원) 2개
- **네트워크 (제조사 공식 사양, [HP QuickSpecs](https://www8.hp.com/h20195/V2/GetPDF.aspx/c08480165))**: 유선 **1 Gbps** (RJ-45, Realtek RTL8111HSH-CG GbE) / 무선 **Wi-Fi 6E (2×2)** + Bluetooth 5.3 *(구성별 Intel AX211 또는 Realtek RTL8852CE)*

### P-코어 / E-코어 하이브리드 CPU 운용 참고 (`i5-1340P` · Hyper-V · VMware · Docker)

- **Hyper-V (직접 VM)**:
  - Windows 11 클라이언트 환경에서 Hyper-V는 루트 스케줄러(root scheduler)를 통해 Windows 호스트 스케줄러가 vCPU를 직접 스케줄링하므로 Thread Director 기반 호스트 스케줄링의 이점을 간접적으로 활용함(단, 게스트 워크로드의 최적 P/E 배치가 직접 보장되지는 않으므로 부하별 실측 필요).
  - 외부 가상 스위치(External Switch)로 Bridged LAN 고정 IP 구성이 수월함.
  - 제약: Windows **Pro 이상** 에디션 필요. 기존 VMware `.vmx` 및 `win-vmware-lab`(`vmrest`)과는 직접 호환되지 않으므로, 한 호스트에 VMware와 혼용하기보다 호스트 단위로 통일하는 편이 관리에 유리함.
- **VMware Workstation (E-코어 쏠림 주의)**:
  - Windows 11에서 VMware 창이 백그라운드로 내려가면 스케줄러(Thread Director 피드백 포함)가 `vmware-vmx.exe`를 E-코어 위주로 배치하거나 Power Throttling(EcoQoS)을 적용하는 사례가 있음.
  - 완화 옵션(워크로드별 검증 권장): AC 전원 연결 시 Windows 전원 모드 **최고 성능** 유지, 관리자 권한 실행, 관리자 PowerShell에서 `vmware-vmx.exe` Power Throttling 비활성화(`powercfg /powerthrottling disable /path "C:\Program Files\VMware\VMware Workstation\x64\vmware-vmx.exe"` — 구버전은 `Program Files (x86)` 경로).
  - 게스트 OS는 P/E 코어를 구분하지 못하므로 VM당 vCPU 과할당을 피하고 워크로드에 맞는 적정 수준(예: 4~6 vCPU)으로 실측 조정 권장.
- **Docker (환경별 동작 차이)**:
  - **Windows 호스트 Docker Desktop (WSL2 백엔드)**:
    - Hyper-V 추상화로 인해 WSL2 내부(`/proc/cpuinfo`, `lscpu`)에서는 물리 P/E 코어 구분이 노출되지 않으며, 컨테이너 `--cpuset-cpus`가 물리 P-코어에 1:1 고정되지 않음. 전원 정책/워크로드에 따라 백그라운드 스로틀링(EcoQoS) 영향을 받는 보고 사례도 있음.
    - 완화: `%USERPROFILE%\.wslconfig`로 `processors`·`memory` 상한을 명시 제어(단, P-코어 배치를 보장하지는 않음), `wsl --update` 최신 유지, Windows 전원 모드 **최고 성능**, 프로젝트/볼륨은 `/mnt/c` 대신 WSL 네이티브 파일시스템 사용.
  - **VMware / Hyper-V Linux VM 내부 Docker**:
    - 게스트 OS가 P/E 토폴로지를 알 수 없으므로 컨테이너 `--cpuset-cpus`로 P/E 분리가 불가능하며, 호스트 하이퍼바이저 스케줄링에 종속됨(VMware는 Power Throttling 해제·적정 vCPU 실측이 핵심, Hyper-V는 Windows 루트 스케줄러를 그대로 따름).
    - 고정 LAN IP·방화벽·멀티 호스트 네트워크 분리가 필요한 환경에서는 Docker Desktop(WSL2, 기본 NAT)보다 Linux VM 내부 Docker가 네트워크 구성 면에서 유리함.
  - **네이티브 Linux Docker (커널 6.1+, cgroup v2)**:
    - cgroup v2 컨테이너 인식 지원 OpenJDK(`11.0.16+`, `15+` / `17+`)는 cgroup CPU 쿼터(`--cpus`)를 읽되 모든 코어가 동일 성능이라고 가정하므로, P/E 혼재 시 Spark·JVM에서 E-코어에 걸린 **Straggler(지연) 태스크**가 전체 스테이지를 늦출 수 있음.
    - 네이티브 Linux에서는 하이브리드 PMU sysfs(`/sys/devices/cpu_core/cpus`, `/sys/devices/cpu_atom/cpus`)로 P/E 논리 코어 번호를 확인한 뒤 `--cpuset-cpus`로 지연 민감/무거운 컨테이너(P-코어)와 경량·백그라운드 컨테이너(E-코어)를 명시 분리 가능.

| 가상화/런타임 | P/E 스케줄링 특성 | Bridged LAN 고정 IP | 비고 |
|---|---|---|---|
| **Hyper-V (직접 VM)** | Windows 루트 스케줄러를 통해 호스트 스케줄링 간접 활용 (워크로드별 실측 필요) | 쉬움 (외부 스위치) | Windows Pro+ 필요, VMware `.vmx` 미호환 |
| **VMware Workstation** | 백그라운드 E-코어 쏠림 가능 → Power Throttling 해제 등 튜닝 권장 | 쉬움 (`VMnet0`) | 기존 팀 VM·`win-vmware-lab`과 호환 |
| **Docker Desktop (WSL2)** | Hyper-V 추상화로 P/E 비노출, `.wslconfig`는 상한만 제어 | 번거로움 (기본 NAT) | 단일 PC 빠른 개발·테스트에 적합 |
| **Linux VM 내부 Docker** | 호스트 하이퍼바이저(Hyper-V/VMware) 스케줄링에 종속 | 쉬움 (VM IP 사용) | 멀티 호스트 고정 IP·방화벽 구성에 유리 |
| **네이티브 Linux Docker** | `cpu_core`/`cpu_atom` sysfs 기반 `--cpuset-cpus` 수동 분리 가능 | 호스트 네트워크 직접 사용 | 커널 6.1+, cgroup v2, OpenJDK 11.0.16+/17+ 권장 |

---

## 3. 저스펙 노트북 (2 + 1대 · 3대 모두 실측)

| 노드 (IP 끝자리) | 모델 | CPU | RAM | 내장 GPU | 디스크 |
|---|---|---|---|---|---|
| `.161` | 삼성 `300E5K/300E5Q` | Intel Core i5-5200U (2C / 4T, 2.20 GHz) | 16 GB (`15.9 GB`) | Intel HD Graphics 5500 (5세대, 24 EU) | `C:` 볼륨 `231.7 GiB` *(약 240–256 GB급 SSD)* |
| `.162` | 삼성 `300E5K/300E5Q` | Intel Core i5-5200U (2C / 4T, 2.20 GHz) | 16 GB (`15.9 GB`) | Intel HD Graphics 5500 (5세대, 24 EU) | `C:` 볼륨 `220.7 GiB` *(약 240–256 GB급 SSD)* |
| `.163` | 삼성 `300E5M/300E5L` | Intel Core i5-7200U (2C / 4T, 2.50 GHz) | 16 GB (`15.9 GB`) | Intel HD Graphics 620 (7세대, 24 EU) | 250 GB SSD × 2 (`C:` `231.7 GiB` + `D:` `VM-Data` `232.8 GiB`) |

### USB · 네트워크 사양 (제조사 공식 사양 기준)

> 대표 트림([NT300E5K-Y56W](https://www.samsung.com/sec/support/model/NT300E5K-Y56W/), [NT300E5M-K54D](https://www.samsung.com/sec/support/model/NT300E5M-K54D/)) 공식 사양 기준입니다. 세부 트림에 따라 무선랜 칩셋은 일부 다를 수 있으며, PC 기동 시 실측 확인이 필요합니다.

| 모델 | 대상 | USB 포트 | 유선랜 (RJ-45) | 무선랜 (Wi-Fi) |
|---|---|---|---|---|
| **삼성 `300E5K / 300E5Q`** | `.161`, `.162` | USB 3.0 Type-A **1개** + USB 2.0 Type-A **2개** *(USB-C 없음)* | **100 Mbps** (Fast Ethernet, 기가비트 미지원) | **802.11 b/g/n (1×1)** *(기본 2.4 GHz, ac 미지원)* |
| **삼성 `300E5M / 300E5L`** | `.163` | USB 3.0 Type-A **1개** + USB 2.0 Type-A **2개** *(USB-C 없음)* | **100 Mbps** (Fast Ethernet, 기가비트 미지원) | **802.11ac (1×1, Wi-Fi 5)** *(최대 PHY 링크 속도 433.3 Mbps, 80 MHz · Short GI 기준)* |

- **운용 참고 (실측 반영)**:
  - 3대 모두 내장 유선랜이 **100 Mbps** 한계이므로, 이를 해소하기 위해 각 노드의 **USB 3.0 포트(1개)에 USB 3.0 기가비트(1 Gbps) 랜카드**를 연결해 `이더넷 2` (`1 Gbps` 고정 IP)로 전환·운용 중임.
    - **`.161`**: `Realtek USB GbE Family Controller` (`Belkin USB-C LAN`, RTL8153, `1 Gbps`) — 기존 내장 100M `이더넷`·`Wi-Fi` 비활성화, `이더넷 2`만 `vmware_bridge` 바인딩 유지.
    - **`.162`**: `Realtek USB GbE Family Controller` (`USB 10/100/1000 LAN`, RTL8153, `1 Gbps`) — 기존 내장 100M `이더넷`·`Wi-Fi` 비활성화, `이더넷 2`만 `vmware_bridge` 바인딩 유지.
    - **`.163`**: `ASIX AX88179 USB 3.0 to Gigabit Ethernet Adapter` (`AX88179B`, `1 Gbps`) — 기존 내장 100M `이더넷`·`Wi-Fi` 비활성화, `이더넷 2`만 `vmware_bridge` 바인딩 유지.
  - 3대 모두 본체 USB 3.0 포트가 1개뿐이며 USB 3.0 랜카드가 해당 포트를 점유하므로, 외장 저장장치 등 추가 고속 USB 장치가 필요할 경우 USB 3.0 유전원 허브 또는 네트워크 스토리지(MinIO 등) 활용을 권장함.

### 내장 GPU 가속 참고

- **HD Graphics 5500 (`.161`, `.162`)**: 5세대 Broadwell QSV(H.264 8-bit 위주), AI 추론 활용 실효성 낮음.
- **HD Graphics 620 (`.163`)**: 7세대 Kaby Lake QSV(H.264 / HEVC 10-bit 하드웨어 인·디코드, VP9 하드웨어 디코드 지원), AI 추론 활용 실효성 낮음.
- **VMware Workstation 제약**: VMware Workstation의 Linux 게스트에서는 Intel 내장 GPU(QSV / OpenVINO) 패스스루가 지원되지 않으므로, 내장 GPU 가속이 필요한 작업은 Windows 호스트 네이티브 프로세스로 실행해야 함.

---

## 4. 호스트별 주요 VM 배치 현황 (참고)

![Enshora 실배포 시스템 아키텍처](images/system-architecture.png)

> 편집 원본: [system-architecture.excalidraw](images/system-architecture.excalidraw) · 벡터 원본: [system-architecture.svg](images/system-architecture.svg)

> 2027-01-03 기준 각 호스트의 VMware Workstation에서 운용 중인 주요 VM 배치 현황입니다. `es-01`(Elasticsearch 단독, Kibana·Logstash 제거)은 `.8`에서 `.161`로 이관해 4 GB로 조정했고, `mongo-01`(1 vCPU / 2 GB)은 `.161` 메모리 압박 완화를 위해 `.161`에서 `.163`으로 이관했습니다. `kafka-01`(`.163`)은 `4 → 3 vCPU`로 조정하고 2번째 물리 SSD(`D:\Virtual Machines\kafka-01-cloud`)로 분리 배치해 공용 3대(`.161`·`.162`·`.163`)를 모두 `3 VM / 6 vCPU`로 균등 구성했습니다. (`mediamtx-01`은 `.163`→`.20`, `gw-01`·`master-01`은 `.8`→`.20`, `worker-02`·`worker-03`은 `.8`→`.14`·`.31` 이관)

| VM IP (끝자리) | VM 이름 | 서비스 / 역할 | 포트 | 호스트 | 할당 vCPU / RAM |
|---|---|---|---|---|---|
| `.164` | `haproxy-01` | L4/L7 로드밸런서 (HTTP / HTTPS) | `80`, `443` | `.163` | 2 vCPU / 2 GB |
| `.165` | `nginx-01` | 프론트엔드 · 리버스 프록시 #1 | `80` | `.162` | 2 vCPU / 2 GB |
| `.166` | `nginx-02` | 프론트엔드 · 리버스 프록시 #2 | `80` | `.161` | 2 vCPU / 2 GB |
| `.167` | `fastapi-01` | 백엔드 API 서버 #1 (`user` `:8000`, `admin` `:8100`, `video` `:8200`) | `8000`, `8100`, `8200` | `.162` | 2 vCPU / 4 GB |
| `.168` | `fastapi-02` | 백엔드 API 서버 #2 (`user` `:8000`, `admin` `:8100`, `video` `:8200`) | `8000`, `8100`, `8200` | `.161` | 2 vCPU / 4 GB |
| `.169` | `db-01` | 서비스 MariaDB (`enshora_user`·`enshora_admin`·`enshora_video`·`enshora_live`) | `3306` | `.162` | 2 vCPU / 4 GB |
| `〃` | `〃` | Hive Metastore 백엔드 DB (`metastore`, 공유) | `3306` | `〃` | `〃` |
| `.170` | `es-01` | Elasticsearch (단독, `analysis-nori`) | `9200` | `.161` | 2 vCPU / 4 GB |
| `.171` | `testdb-01` | 부하테스트 · 검증용 MariaDB | `3306` | `.8` | 2 vCPU / 8 GB |
| `.172` | `mongo-01` | MongoDB (상품 이벤트 적재) | `27017` | `.163` | 1 vCPU / 2 GB |
| `.173` | `mediamtx-01` | MediaMTX WHIP / WHEP · 녹화 업로더 (`enshora-live-recorder`) | `8889/TCP` | `.20` | 1 vCPU / 4 GB |
| `〃` | `〃` | Live API (`live`) | `8000` | `〃` | `〃` |
| `〃` | `〃` | MediaMTX WebRTC 미디어 스트림 | `8189/UDP` | `〃` | `〃` |
| `.180` | `kafka-01` | Kafka 4.4.0 브로커 (KRaft, `.163` `D:` SSD 분리) | `9092` | `.163` | 3 vCPU / 4 GB |
| `〃` | `〃` | Debezium Connect (Mongo / ES Sink) | `8083` | `〃` | `〃` |
| `〃` | `〃` | Kafbat UI *(온디맨드 — 평소 중지, 상시 관제는 공유 Grafana `.251:3000`)* | `8080` | `〃` | `〃` |
| `.181` | `gw-01` | Hadoop 3.4.3 · Spark 4.1.4 게이트웨이 클라이언트 (`hdfs`/`yarn`/`spark-submit`/`spark-sql`) | — | `.20` | 2 vCPU / 2 GB |
| `〃` | `〃` | Hive Standalone Metastore 4.1.0 (`db-01` `.169:3306` 연동) | `9083` | `〃` | `〃` |
| `.182` | `master-01` | Hadoop HDFS NameNode (RPC / Web UI) | `9000`, `9870` | `.20` | 2 vCPU / 4 GB |
| `〃` | `〃` | Hadoop YARN ResourceManager (Web UI) | `8088` | `〃` | `〃` |
| `〃` | `〃` | Spark History Server | `18080` | `〃` | `〃` |
| `〃` | `〃` | Apache ZooKeeper 3.9.7 (Standalone) | `2181` | `〃` | `〃` |
| `.183` | `worker-01` | Hadoop HDFS DataNode | `9866` | `.8` | 2 vCPU / 4 GB |
| `〃` | `〃` | Hadoop YARN NodeManager | `8042` | `〃` | `〃` |
| `〃` | `〃` | Spark 외부 셔플 서비스 | `7337` | `〃` | `〃` |
| `.184` | `worker-02` | Hadoop HDFS DataNode | `9866` | `.14` | 2 vCPU / 4 GB |
| `〃` | `〃` | Hadoop YARN NodeManager | `8042` | `〃` | `〃` |
| `〃` | `〃` | Spark 외부 셔플 서비스 | `7337` | `〃` | `〃` |
| `.185` | `worker-03` | Hadoop HDFS DataNode | `9866` | `.31` | 2 vCPU / 4 GB |
| `〃` | `〃` | Hadoop YARN NodeManager | `8042` | `〃` | `〃` |
| `〃` | `〃` | Spark 외부 셔플 서비스 | `7337` | `〃` | `〃` |

- **Live 배치** — [005 Live 서비스](changes/005-msa-live-service/PLAN.md)에 따라 `mediamtx-01`(`.173`)에서 Live API와 MediaMTX를 분리 실행합니다.

- **Windows 호스트 네이티브 서비스 (`.161`, `.162`)**:
  - **MinIO 2노드 분산 클러스터** (`C:\enshora\minio`, API `:9000` / Console `:9001`, 노드당 2볼륨 `data-01`·`data-02` 총 4볼륨 Erasure Coding 구성, 작업 스케줄러 `Enshora-MinIO` 자동 실행, [08-minio-win.ps1](../infra/vm-bootstrap/08-minio-win.ps1))
  - USB 3.0 1 Gbps 전환 후 128 MiB 실측 처리량: PUT 최대 `68.7 MiB/s` (`576 Mbps`), GET 최대 `107.1 MiB/s` (`898 Mbps`) ([실측 기록](evidence/benchmark/2026-12-29-minio-usb3-1gbe-throughput.md)).
  - 두 호스트 모두 `C:\enshora` 및 `C:\Users\Playdata\Documents\Virtual Machines`를 Windows Defender 실시간 검사 예외로 등록해 빌드 및 스토리지·VM 디스크 I/O 지연을 최소화함.

---

## 5. 호스트별 여유 자원 실측 및 팀 IP 대역 현황 (`2027-01-03` 기준)

### 물리 호스트 7대 실측 현황

| 호스트 | 담당 | CPU | RAM (여유 / 전체) | `C:` 디스크 여유 | 기동 중 VM | 비고 |
|---|---|---|---|---|---|---|
| **`.8`** | 경호 | 12C / 16T | **12.6 GB** / 31.2 GB | 96.1 GB (`G:` 91.3 GB) | `testdb-01`, `worker-01`, `postgres-01`(NAT `.100.200`, 1C/2G) | `testdb-01` 중지 시 ~20 GB 여유 |
| **`.31`** | 희정 | 12C / 16T | **9.3 GB** / 31.6 GB | **159.2 GB** | `worker-03` | 디스크 여유 1위 |
| **`.20`** | 세훈 | 12C / 16T | **8.0 GB** / 31.2 GB | 105.6 GB | `mediamtx-01`, `gw-01`, `master-01` | — |
| **`.14`** | 자연 | 12C / 16T | **10.8 GB** / 31.6 GB | **16.4 GB** ⚠️ | `worker-02` | 디스크 여유 부족 |
| `.162` | 공용 | 2C / 4T | 9.0 GB / 15.9 GB | 91.0 GB | `nginx-01`, `fastapi-01`, `db-01` (+MinIO) | `2027-01-03` 실측 |
| `.163` | 공용 | 2C / 4T | 7.5 GB / 15.9 GB | 154.0 GB (`D:` 222.9 GB) | `haproxy-01`, `kafka-01`(`D:`), `mongo-01` | `2027-01-03` 실측 (`mongo-01` 이관 · `kafka-01` 3 vCPU/`D:` 분리 · Kafbat 온디맨드) |
| `.161` | 공용 | 2C / 4T | 6.7 GB / 15.9 GB | 98.9 GB | `nginx-02`, `fastapi-02`, `es-01` (+MinIO) | `2027-01-03` 실측 (`mongo-01` 이관·정리 후 RAM·디스크 회수) |

### 팀 고정 IP 대역 현황 (`.161 ~ .200`, 총 40개)

- **사용 중 (19개)**: `.161 ~ .173` (호스트 3대 + 서비스 VM 10대), `.180 ~ .185` (Kafka · Hadoop/Spark 6대)
- **여유 IP (21개)**: `.174 ~ .179` (6개), `.186 ~ .200` (15개)
