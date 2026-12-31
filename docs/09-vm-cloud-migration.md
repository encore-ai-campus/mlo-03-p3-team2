# 운영 VM 16대 Cloud-Init 경량 이미지 전면 교체 보고서

> 기준일: `2026-12-30` (사후 전수 점검·보정 반영: `2026-12-31`) · 대상: 온프레미스 노트북 7대(`.8`, `.14`, `.20`, `.31`, `.161`, `.162`, `.163`) 위 운영 VM 16대 전체

기존 수동 설치 기반(`basevm.ovf`) 운영 VM 16대를 **Ubuntu 24.04 Standard Cloud Image (`-CloudInit`)** 기반의 경량·표준화된 VM으로 전면 교체한 배경, 이미지 선정 벤치마크, 무손실 이관 절차, 그리고 교체 전·후 실측 이점을 정리한 문서입니다.

---

## 1. 교체 전 상황 및 문제점

교체 전 운영 VM 16대는 초기 실습용 `basevm.ovf` 이미지를 복제해 수동으로 패키지와 서비스를 누적 설치한 상태였으며, 다음 문제가 누적되어 있었습니다.

1. **높은 OS 기본 메모리·디스크 점유**
   - 16대 VM의 합산 실사용 RAM이 **21,699 MB (약 21.2 GB)**에 달했고, 특히 저스펙 노트북 3대(`.161`·`.162`·`.163`, 각 16 GB RAM)에서 Windows 호스트 여유 메모리가 빠듯해지는 원인이 되었습니다.
   - OS 이미지·캐시·불필요한 백그라운드 데몬(`multipathd`, `ModemManager`, `udisks2`, `unattended-upgrades`, `fwupd-refresh` 등)과 잔여 파일이 누적되어 16대 합산 디스크 사용량이 **155.0 GB**에 달했습니다.
2. **HDFS 저장 공간 부족**
   - `worker-01~03`의 루트 디스크가 기존 OS·캐시(노드당 13~14 GB)에 크게 잠식되어, 3노드 전체 HDFS Present Capacity가 **15.50 GB**에 불과했습니다.
3. **부트스트랩 스크립트와 실운영 환경 간 드리프트(Drift)**
   - 운영 중 추가된 항목들(FastAPI 멀티 서비스 `user`/`admin`/`video`, `enshora-admin`·`enshora-live` 시스템 계정, Nginx MinIO 프록시 `/media/clips/`·`/media/products/`, DB·ES·Kafka·Mongo Prometheus Exporter, `mediamtx-01` Live API 통합, Jenkins `root` SSH 설정)이 초기 부트스트랩 스크립트에 반영되어 있지 않아, 장애 시 클린 VM에서 즉시 재구축하기 어려웠습니다.
4. **신규 VM 프로비저닝 속도 및 일관성 부족**
   - 기존 `basevm.ovf`는 NAT·고정 IP(`192.168.100.204`)·SSH 비활성화 상태에서 시작해 수동 개입이 많았고, VM마다 설치된 운영·진단 CLI 유틸리티가 달라 트러블슈팅 효율이 떨어졌습니다.

---

## 2. 베이스 이미지 선정 (Standard Cloud vs Minimal Cloud 실측)

2 vCPU / 2 GB RAM 동일 조건(VMware Workstation, Ubuntu 24.04.5 LTS)에서 두 후보 이미지를 직접 실측 비교했습니다.

| 항목 | Ubuntu 24.04 Standard Cloud (`.ova`) | Ubuntu 24.04 Minimal Cloud (`.img`) |
|---|---|---|
| 베이스 이미지 크기 | `551 MB` | `233 MB` |
| VMware 디스크 컨트롤러 호환 | `lsilogic`·`sata0`·`nvme0` 정상 부팅 | `lsilogic`·`sata0`·`nvme0` 커널 패닉 (`ide0:0`만 부팅) |
| `open-vm-tools` / `guestinfo` | 기본 내장 (시드 ISO 없이 **13초** 무인 부팅) | 미내장 (별도 시드 ISO·수동 설치 필요) |
| 데몬 정리 후 실사용 RAM | **285 MB** (`AnonPages` 24.3 MB, `node-exporter`·공통 패키지 34종 포함) | 307 MB (`AnonPages` 30~44 MB, 기본 상태) |
| **결론** | **채택** (RAM 더 적고 VMware 네이티브 호환·무인 부팅 지원) | 탈락 (스토리지 드라이버 부재·운용 복잡도 높음) |

---

## 3. 16대 운영 VM 무손실 교체 절차

서비스 중단 시간과 데이터 유실 위험을 최소화하기 위해 **사전 빌드 → 클라우드 동기화 → 호스트별 순차 교체** 방식으로 진행했습니다.

1. **사전 OVA 빌드 (`WIN-CKH` 빌드 호스트)**
   - 16대 운영 VM의 실제 설정·서비스·Exporter·권한을 감사한 뒤, `WIN-CKH`에서 Ubuntu 24.04 Standard Cloud 기반으로 16대 각각의 프로덕션 동일 `.ova` 이미지를 사전 빌드했습니다.
2. **Google Drive 동기화 및 로컬 SSD 스테이징**
   - 16개 `.ova`(총 `31.03 GB`)를 Google Drive(`mlo-03-p3-team2/vm-cloud-migration/`)로 동기화한 뒤, 작업 노트북 로컬 SSD로 오프라인 다운로드해 호스트 전송 속도를 확보했습니다.
3. **호스트별 순차 교체 및 데이터 무손실 이관**
   - 기존 16대 레거시 VM은 **삭제하지 않고 전원 OFF 상태로 보존**하고, 신규 VM은 `<이름>-cloud`로 임포트해 동일 고정 IP로 교체했습니다.
   - 상태 저장 서비스는 교체 직전 덤프/아카이브를 추출해 즉시 복원·검증했습니다:
     - **`db-01` (`.169`)**: 전체 `mariadb-dump` (`2.29 MB`) 복원 + `mysqld-exporter` (`:9104`) 검증
     - **`testdb-01` (`.171`)**: 19개 DB 전체 덤프 (`21.92 MB`) 복원
     - **`es-01` (`.170`)**: 단일 노드 정지 상태에서 `/var/lib/elasticsearch` + `elasticsearch.keystore`를 이관해 5개 인덱스 문서 수 100% 일치 확인 (`enshora_products` 29,796건, `search_bench_enshora` 200,000건, `enshora.catalog.product.v2` 4,379건 등; 운영 정기 백업·복구에는 공식 [Elasticsearch Snapshot and Restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore) 사용 권장)
     - **`mongo-01` (`.172`)**: 초기 교체 시 `mongo-01-full.archive.gz`가 빈 파일(20B)로 추출돼 사후 전수 점검(`2026-12-31`)에서 `admin.team` 계정·`mongodb-exporter` 인증 URI 및 `mongo-01-legacy.ova` 원본 데이터(`enshora` 4,379건 + 교체 후 CDC 7건 = **4,386건**, `test` 21개 컬렉션 790,354건)를 무손실 복원(상세는 8장 참고)
     - **`kafka-01` (`.180`)**: `/var/lib/kafka` (`13.28 MB`) + `/etc/kafka/config/*` 이관, `/etc/kafka/config/connect-debezium.properties`의 `bootstrap.servers`/`rest.advertised.host.name`을 운영 IP(`192.168.0.180`)로 반영하고, 새 `db-01` 덤프 복원으로 초기화된 MariaDB binlog 포지션에 맞춰 Debezium MariaDB Source 4개(`enshora-mariadb-source`, `enshora-user-mariadb-source`, `enshora-live-mariadb-source`, `enshora-video-mariadb-source`)를 `snapshot.mode=no_data`로 오프셋 리셋(`STOP → DELETE /offsets → RESUME`) 후 재개. 또한 `es-01`의 `/etc/elasticsearch/certs/http_ca.crt`로 `/etc/kafka/config/es-truststore.jks`를 재생성해 ES Sink 2개(`enshora-products-es-sink`, `enshora-user-products-es-sink-v2`)와 MongoDB Sink 1개 포함 활성 커넥터 **7/7 `RUNNING`** 확인
     - **Hadoop 클러스터 (`.181`~`.185`)**: `master-01` NameNode `fsimage`/edits + ZooKeeper 데이터 복원, `worker-02`/`worker-03` DataNode 블록(`2.32 GB` / `2.29 GB`) 직접 이관 → `Live datanodes (3)`, `Missing blocks: 0`, `YARN 3/3 RUNNING` 확인
   - **Jenkins 배포 호환**: Cloud-Init 기본 잠금 상태인 `root` 비밀번호를 설정하고 `/root/.ssh/authorized_keys`의 forced-command를 제거해 16대 전체 `root` SSH(키·비밀번호) 접속을 검증했습니다. 교체 직후 Jenkins `live` 잡(`.173`)의 `known_hosts` 구 호스트 키를 정리하고 녹화 업로더 환경(`ffmpeg`, `/var/lib/mediamtx/recordings`, `/etc/enshora-live-recorder.env`)을 복구해 `#242` 배포 `SUCCESS`까지 확인했습니다([#299](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/299)).

---

## 4. 교체 전·후 실측 비교 (16대 전체)

> 교체 후 수치는 `2026-12-30` 전체 16대 정상 운영 상태 실측(`free -m`, `df -h /`) 기준입니다.

| VM IP | 호스트명 | 물리 호스트 | 교체 전 RAM | 교체 후 RAM | RAM 변화 | 교체 전 디스크 | 교체 후 디스크 |
|---|---|---|---:|---:|---:|---|---|
| `.164` | `haproxy-01` | `.163` | 630 MB | 340 MB | -290 MB (-46.0%) | 6.5 GB | 2.0 GB / 19 GB (11%) |
| `.165` | `nginx-01` | `.162` | 567 MB | 296 MB | -271 MB (-47.8%) | 6.4 GB | 2.0 GB / 19 GB (11%) |
| `.166` | `nginx-02` | `.161` | 627 MB | 303 MB | -324 MB (-51.7%) | 6.4 GB | 2.0 GB / 19 GB (11%) |
| `.167` | `fastapi-01` | `.162` | 1,136 MB | 704 MB | -432 MB (-38.0%) | 10.0 GB | 2.4 GB / 24 GB (11%) |
| `.168` | `fastapi-02` | `.161` | 1,160 MB | 827 MB | -333 MB (-28.7%) | 11.0 GB | 2.4 GB / 24 GB (11%) |
| `.169` | `db-01` | `.162` | 944 MB | 625 MB | -319 MB (-33.8%) | 7.2 GB | 2.4 GB / 29 GB (9%) |
| `.170` | `es-01` | `.161` | 2,485 MB | 2,815 MB | +330 MB *(JVM 힙)* | 8.0 GB | 3.5 GB / 29 GB (13%) |
| `.171` | `testdb-01` | `.8` | 697 MB | 657 MB | -40 MB (-5.7%) | 9.9 GB | 3.4 GB / 38 GB (9%) |
| `.172` | `mongo-01` | `.161` | 604 MB | 386 MB | -218 MB (-36.1%) | 7.7 GB | 3.2 GB / 24 GB (14%) |
| `.173` | `mediamtx-01` | `.20` | 820 MB | 521 MB | -299 MB (-36.5%) | 9.9 GB | 2.2 GB / 24 GB (10%) |
| `.180` | `kafka-01` | `.163` | 3,077 MB | 1,646 MB | -1,431 MB (-46.5%) | 8.9 GB | 5.9 GB / 29 GB (21%) |
| `.181` | `gw-01` | `.20` | 1,033 MB | 612 MB | -421 MB (-40.8%) | 13.0 GB | 5.3 GB / 29 GB (19%) |
| `.182` | `master-01` | `.20` | 1,832 MB | 1,341 MB | -491 MB (-26.8%) | 9.1 GB | 5.4 GB / 29 GB (19%) |
| `.183` | `worker-01` | `.8` | 1,579 MB | 841 MB | -738 MB (-46.7%) | 14.0 GB | 6.2 GB / 33 GB (19%) |
| `.184` | `worker-02` | `.14` | 2,513 MB | 831 MB | -1,682 MB (-66.9%) | 13.0 GB | 7.0 GB / 33 GB (22%) |
| `.185` | `worker-03` | `.31` | 1,995 MB | 825 MB | -1,170 MB (-58.6%) | 14.0 GB | 7.0 GB / 33 GB (22%) |
| **합계** | **16대 전체** | **7대 호스트** | **21,699 MB** | **13,570 MB** | **-8,129 MB (-37.5%)** | **155.0 GB** | **62.3 GB (-59.8%)** |

---

## 5. 교체 후 얻은 주요 이점

1. **운영 메모리 7.94 GB (-37.5%) 절감**
   - 16대 전체 실사용 RAM이 `21.19 GB → 13.25 GB`로 감소해, 특히 16 GB 저스펙 호스트(`.161`·`.162`·`.163`)의 스왑·메모리 압박이 크게 완화되었습니다.
2. **게스트 디스크 사용량 92.7 GB (-59.8%) 절감 및 HDFS 용량 5.4배 확대**
   - 16대 게스트 OS 합산 디스크 사용량이 `155.0 GB → 62.3 GB`로 크게 줄었고, 레거시 VM 16대를 `.ova`로 아카이브한 뒤 물리 호스트에서 정리해 7대 호스트 SSD 여유 공간 약 **170+ GB**를 회수했습니다.
   - Hadoop HDFS Present Capacity가 **`15.50 GB → 84.19 GB` (+68.7 GB)**로 확대되어 Bronze/Gold 파이프라인 적재 여유가 크게 늘었습니다.
3. **공통 운영 환경 및 CLI 패키지 34종 표준화**
   - 모든 VM이 동일한 `00-common.sh` 기반(NIC 자동 감지 `ens192`, 불필요 데몬 비활성화, `net-tools`·`dnsutils`·`jq`·`htop`·`lsof`·`sysstat`·`rsync`·`tmux` 등 34개 공통 패키지)으로 통일되어 장애 진단 속도가 향상되었습니다.
4. **Cloud-Init `guestinfo` 무인 프로비저닝 체계 확립**
   - 시드 ISO 없이 `bootstrap-vm.ps1 -CloudInit`만으로 계정·IP·호스트명·SSH 기본 설정까지 자동화할 수 있습니다(`-AllowRootSsh` 지정 시 `00-root-login.conf` 생성 및 기존 `/root/.ssh/authorized_keys` forced-command 정리; `root` 비밀번호는 `-RootPassword`/`$env:ROOT_PASSWORD` 명시 시에만 설정, Jenkins 공개키는 별도 등록 필요).
5. **실배포 기준 부트스트랩 스크립트 동기화**
   - 교체 과정에서 확인된 운영 드리프트를 모두 `infra/vm-bootstrap/` 현행 스크립트에 반영하고, 기존 초기 스크립트는 `infra/vm-bootstrap/reference/`로 분리 보관했습니다.

---

## 6. 부트스트랩 스크립트 구조 개편 (`infra/vm-bootstrap/`)

실제 운영 VM 16대에 배포된 구성을 클린 VM에서 그대로 재현할 수 있도록 스크립트를 개편했습니다.

- **기존 스크립트 보관**: [infra/vm-bootstrap/reference/](../infra/vm-bootstrap/reference/README.md) — 초기 `basevm.ovf`·단일 서비스 기준 원본 스크립트 보존
- **실배포 기준 스크립트 교체** ([infra/vm-bootstrap/README.md](../infra/vm-bootstrap/README.md)):
  - `00-common.sh`: `-AllowRootSsh` / `ALLOW_ROOT_SSH=true` 시 `00-root-login.conf` 생성, 기존 `/root/.ssh/authorized_keys` forced-command 제거 및 `ROOT_PASSWORD` 명시 시에만 `root` 비밀번호 설정
  - `02-nginx.sh`: MinIO 2노드 프록시(`/media/replays/`, `/media/live-loops/`, `/media/products/`, `/media/clips/`) 기본 적용 + `/var/cache/nginx/minio` 생성 (기존 SMB 마운트는 `NGINX_MEDIA_MODE=smb` 옵션 유지)
  - `03-fastapi.sh`: `FASTAPI_MODE=multi` 기본 적용 — `user` (`:8000`)·`admin` (`:8100`, `enshora-admin` 계정 + 워커 2종)·`video` (`:8200` + 동기화 워커 1종) 디렉터리·유닛 일괄 준비 (`current` 일반 디렉터리 미생성으로 심볼릭 링크 배포 충돌 방지)
  - `04-db.sh` / `05-es.sh` / `06-kafka.sh` / `07-mongo.sh`: 운영과 동일한 Prometheus Exporter(`mysqld_exporter` `:9104`, `elasticsearch_exporter` `:9114`, `kafka_exporter` `:9308`, `mongodb_exporter` `:9216`) 설치 지원 (`INSTALL_EXPORTER=true` 기본값, 인증 정보는 `EnvironmentFile`로 분리; `05-es.sh` Exporter 기동 시 `ES_PASSWORD` 필수, `06-kafka.sh` 기본 `KAFKA_DATA_DIR=/var/lib/kafka`)
  - `08-minio-win.ps1`: Windows 작업 스케줄러 등록을 `schtasks /Create` 기본값(`PT72H`·배터리 시 종료·자동 재시작 없음)에서 `Register-ScheduledTask` + `New-ScheduledTaskSettingsSet`으로 전환해 `ExecutionTimeLimit=PT0S`(무제한)·배터리 옵션 해제·`RestartCount=3`(`PT1M`)을 명시하고, 재시작 시 기존 `minio.exe` 종료 및 포트 해제 확인 후 기동하도록 보강 ([#352](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/352))
  - `11-mediamtx.sh`: MediaMTX + `ffmpeg` + `/var/lib/mediamtx/recordings` + Live API(`enshora-live` 계정, Python 3.14, `enshora-live.service`·`enshora-live-product-sync.service`·`enshora-live-recorder.service`) 통합 설치 (`INSTALL_LIVE_API=true` 기본값; `MINIO_ACCESS_KEY`/`MINIO_SECRET_KEY` 전달 시 `/etc/enshora-live-recorder.env` 자동 생성)
  - `bootstrap-vm.ps1`: `-AllowRootSsh`와 별도 `-RootPassword`(`$env:ROOT_PASSWORD`) 분리 전달, `node-exporter`·`prometheus`·`grafana`를 제외한 역할 실행 후 `16-node-exporter.sh` 자동 실행(`-SkipNodeExporter`로 생략 가능, 최소 환경변수만 전달), `-AutoStart`(`-AutoStartOrder`) 지정 시 `vmautostart.xml` 등록 및 `VmwareAutostartService` 자동 시작 설정 지원

---

## 7. 실배포 기준 스크립트 클린 검증 (`WIN-CKH`)

교체된 현행 스크립트(`infra/vm-bootstrap/`)가 클린 Ubuntu 24.04 Standard Cloud 이미지에서 오류 없이 실운영 구성을 재현하는지 `WIN-CKH` VMware Workstation(NAT `192.168.0.2`)에서 검증했습니다. (문법 검사: Git Bash `bash -n` 19/19 통과, PowerShell AST 0 오류)

| 검증 대상 (`bootstrap-vm.ps1 -CloudInit`) | 종료 코드 | 검증 항목 |
|---|---|---|
| `nginx` (`-AllowRootSsh`) | `EXIT=0` | `nginx` active, `/media/clips/`·`/media/products/` 프록시, `/var/cache/nginx/minio`, `node-exporter` active, `root` 비밀번호 해제 및 `00-root-login.conf` |
| `fastapi` (`-AllowRootSsh`) | `EXIT=0` | Python `3.14.11`, `enshora-admin` 계정, `enshora-*.service` 6종, `current` 디렉터리 충돌 없음, `node-exporter` active, `root` 비밀번호 해제 |
| `db` | `EXIT=0` | `mariadb` active, `mysqld-exporter` (`:9104`, `mysql_up 1`) active, `node-exporter` active |
| `es` | `EXIT=0` | `elasticsearch` active (`analysis-nori`), `elasticsearch-exporter` (`:9114`) active, `node-exporter` active |
| `kafka` | `EXIT=0` | `kafka` (`log.dirs=/var/lib/kafka`) active, `kafbat-ui` active, `kafka-exporter` (`:9308`) active, `node-exporter` active |
| `mongo` | `EXIT=0` | `mongod` active, `mongodb-exporter` (`:9216`) active, `node-exporter` active |
| `mediamtx` (`-AllowRootSsh`) | `EXIT=0` | `mediamtx` active, Python `3.14.11`, `ffmpeg`, `enshora-live` 계정, `enshora-live*.service` 3종, `node-exporter` active, `root` 비밀번호 해제 |

> 검증에 사용한 임시 VM 폴더(`D:\vm-verify-prod`)는 테스트 완료 후 삭제했습니다.

---

## 8. 사후 전수 점검(레거시 OVA 1:1 대조) 및 보정 내역 (`2026-12-31`)

교체 완료 후 `mongo-01`·`nginx-01`은 레거시 OVA에서 누락 데이터·SSH 키를 직접 복원하고, 나머지 14대 레거시 OVA도 네트워크가 차단된 임시 VM(`hostonly`, NIC 비연결)으로 1대씩 격리 부팅해 운영 Cloud-Init VM과 계정·SSH 키·DB·설정·시스템드 유닛·크론잡을 1:1 대조했습니다. 이어서 팀원 SSH 접속, Kafbat UI, Windows 호스트 MinIO 클러스터, 전체 VM 자동 시작 설정 점검까지 포함해 발견된 이관 누락·권한·설정 드리프트 8건을 모두 복구했습니다.

| 대상 VM / 호스트 | 발견 내용 | 조치 및 검증 결과 |
|---|---|---|
| **`mongo-01` (`.172`)** | `/etc/mongod.conf`에 `authorization: enabled`가 켜져 있으나 `admin` DB `team` 계정 누락(`enshora-user-products-mongodb-sink-v2` Task 0 `AuthenticationFailed`), `mongodb-exporter` 무인증 접속, 초기 덤프(20B) 누락 | `admin.team` 계정(`root` 권한) 생성, `/etc/default/mongodb-exporter` 인증 URI 반영(`mongodb_up 1`), `mongo-01-legacy.ova`에서 `enshora.products` 4,379건(`--drop` 미사용으로 교체 후 CDC 7건 보존 → **4,386건**, MariaDB `enshora_user.products`·ES `enshora.catalog.product.v2`와 3곳 100% 일치) 및 `test` DB 21개 컬렉션(790,354건) 복원, 커넥터 Task 0 재시작(`RUNNING`) 및 Discord 복구 알림 확인 |
| **`nginx-01` (`.165`)** | `/root/.ssh/authorized_keys` 및 `/home/test/.ssh/authorized_keys` 비어 있음(0B) | `nginx-01-legacy.ova`에서 원본 `/root/.ssh/authorized_keys`(`enshora-lab-key`, 97B)와 `/home/test/.ssh/authorized_keys`(`playdata@DESKTOP-QRQIUJN`, `enshora-lab-key`, 203B) 및 권한(`700`/`600`) 복구 |
| **`master-01`, `worker-01~03` (`.182`~`.185`)** | 이관 과정에서 `/home/hadoop` 디렉터리 소유권·권한이 `root:root (755)`로 변경되어 `hadoop` 계정의 홈 디렉터리 쓰기 불가 | 4대 모두 `chown hadoop:hadoop /home/hadoop && chmod 750 /home/hadoop`으로 원본 권한 복구(`/home/hadoop/.ssh` `700` 유지, `core-site.xml`의 `hadoop.http.staticuser.user = hadoop` 5대 전체 반영 확인) |
| **`kafka-01` (`.180`, Kafbat UI)** | `/etc/kafbat/config.yml`의 `bootstrap-servers`에 사전 빌드 시점 임시 IP(`192.168.0.231:9092`)가 남아 있어 Kafbat UI(`:8080`)에서 Kafka 클러스터가 `OFFLINE`으로 표시됨 | `192.168.0.180:9092`로 수정(`/etc/kafbat/config.yml.bak` 백업) 후 `kafbat-ui.service` 재시작 → `http://192.168.0.180:8080/api/clusters` **`ONLINE`**(`brokerCount: 1`, `topicCount: 31`, `onlinePartitionCount: 121`, `controller: KRAFT`) 확인 (`/opt/kafka/config`·`/etc/systemd/system` 내 `.231` 잔존 없음) |
| **SSH `known_hosts` (팀 PC 7대 · `.251` · Hadoop)** | Cloud-Init VM 교체로 각 VM의 `/etc/ssh/ssh_host_*` 키가 신규 발급되어, 기존 레거시 VM 공통 호스트 키가 남아 있던 클라이언트·서버에서 `gw-01`(`.181`)·`fastapi-01/02`(`.167`/`.168`) 등 SSH 접속 시 호스트 키 불일치 오류 발생 (1차 정리 시 `.14`·`.20`에서는 이전 `ssh-keygen -R` 백그라운드 루프가 파일 락을 유지해 덮어쓰기 미반영) | 물리 PC 7대(`.8`, `.14`, `.20`, `.21`, `.161`, `.162`, `.163`, 원본 `known_hosts.bak` 백업)와 공유 인프라 서버(`.251` `/home/team02/.ssh/known_hosts`)에서 16대 VM 구 키 일괄 제거(`.14`·`.20`는 잔존 `ssh-keygen -R` 부모 루프 종료 후 `.14` 86줄·`.20` 88줄 제거 및 6대 원격 PC 전체 `remaining_stale=0` 재검증, `.14 → .167`/`.168` 새 ED25519 호스트 키 정상 등록 확인), `gw-01`·`master-01`의 `/home/hadoop/.ssh/known_hosts`를 현재 Hadoop 5대 새 호스트 키로 갱신(`master-01 → master-01, worker-01~03` 무비밀번호 SSH 정상 확인) |
| **개인 노트북 4대 SSH 키 상호 등록 (전체 VM 16대 · 노트북 7대)** | 특정 AI 모델·에이전트가 보안 정책상 `~/.env` 파일 읽기를 거부해 비밀번호 기반 SSH 접속에 실패하고, 팀원별 기본 키(`~/.ssh/id_ed25519`)가 없거나 각 VM·타인 노트북에 등록되지 않아 접속 불편 발생 | 개인 노트북 4대(`.8`·`.14`·`.20`·`.21`)에 기본 ED25519 키(`~/.ssh/id_ed25519`) 확보(`.20` 기존 유지, `.8`/`.14`/`.21` 신규 생성) 후 전체 VM 16대(`/home/test/.ssh/authorized_keys` 및 Hadoop 5대 `/home/hadoop/.ssh/authorized_keys`)와 원격 Windows 노트북 6대(`.14`, `.20`, `.21`, `.161`, `.162`, `.163`의 `C:\ProgramData\ssh\administrators_authorized_keys` + `~/.ssh/authorized_keys`, `SYSTEM`·`Administrators` 전용 ACL 적용)에 4명 공개키 일괄 등록(`.8` `administrators_authorized_keys`는 관리자 PowerShell에서 반영), `.8` → 10개 타겟 무비밀번호 SSH `10/10` 통과 확인 |
| **MinIO 호스트 (`.161` · `.162`, `Enshora-MinIO`)** | `08-minio-win.ps1`의 `schtasks /Create` 기본값(`ExecutionTimeLimit=PT72H`, 배터리 전환 시 종료 `True`, `RestartCount=0`)이 그대로 적용되어 `.162` MinIO가 `12/31 12:42`경 종료(`0x41306`)되고 쓰기 쿼럼(3/4) 상실(`HTTP 503`, `.173` 라이브 썸네일 저장 503 실패 2건), `.161`도 `19:02`경 동일 제한 도달 우려 ([#352](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/352)) | `.162` 작업 설정 변경(`ExecutionTimeLimit=PT0S`, `StopIfGoingOnBatteries=False`, `DisallowStartIfOnBatteries=False`, `RestartCount=3`, `RestartInterval=PT1M`) 후 기동해 양쪽 8개 헬스체크 `200` 확인 → `.161` 동일 설정 반영 후 기존 PID(`5452`)·포트 해제 확인 뒤 계획 재시작(약 1.1초, 새 PID `8312`) → `.161`·`.162` 모두 `/live`·`/ready`·`/cluster`(쓰기 쿼럼 3)·`/cluster/read`(읽기 쿼럼 2) `200` 확인 및 `infra/vm-bootstrap/08-minio-win.ps1` 동기화 |
| **전체 물리 호스트 7대 VM 자동 시작 (`vmautostart.xml`)** | Cloud-Init 교체 후 7대 호스트의 `C:\ProgramData\VMware\VMware Workstation\vmautostart.xml`이 구 레거시 경로를 가리키거나 비어 있었고(`.8`/`.14`/`.31`은 `VmwareAutostartService`가 `Manual`), `.162`에는 구 경로를 가리키는 깨진 예약 작업 `StartVM-nginx-01/02`(트리거 없음)가 잔존 | 7대 호스트 기존 `vmautostart.xml` 백업 후 운영 `-cloud.vmx` 16대 전량 등록(`.8`: `worker-01 → testdb-01`, `.14`: `worker-02`, `.20`: `master-01 → gw-01 → mediamtx-01`, `.31`: `worker-03`, `.161`: `es-01 → mongo-01 → fastapi-02 → nginx-02`, `.162`: `db-01 → fastapi-01 → nginx-01`, `.163`: `kafka-01 → haproxy-01`), 7대 모두 `VmwareAutostartService` `Automatic` 설정(실행 중 VM·서비스 무중단 유지), `.162` 구 `StartVM-nginx-01/02` 제거 및 `bootstrap-vm.ps1 -AutoStart` 반영 |

- **향후 VM 교체 · 신규 구축 시 SSH 키 표준 절차 (`.env` 미의존)**:
  - 특정 AI 모델·에이전트가 `~/.env` 조회를 거부하는 환경에서도 비밀번호나 `-i` 옵션 없이 즉시 SSH 접속할 수 있도록, 신규·교체 VM 및 물리 노트북 구축 시 **팀원 개인 노트북 4대(`.8`, `.14`, `.20`, `.21`)의 기본 공개키(`~/.ssh/id_ed25519.pub`)를 모두 등록**하는 것을 표준 절차로 유지합니다.
  - **Linux VM**: `/home/test/.ssh/authorized_keys`(Hadoop 노드는 `/home/hadoop/.ssh/authorized_keys` 포함)에 4명 공개키 등록 후 권한 `700`/`600` 설정.
  - **Windows 물리 노트북**: `Administrators` 그룹 계정은 `C:\ProgramData\ssh\administrators_authorized_keys`를 사용하므로 해당 파일(및 `~/.ssh/authorized_keys`)에 4명 공개키를 등록하고 `icacls C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant "*S-1-5-18:(F)" /grant "*S-1-5-32-544:(F)"`로 ACL을 고정합니다.

- **배포 · 실서비스 · 모니터링 최종 검증**:
  - **Jenkins 무중단 배포**: `frontend` `#501`(`blue → green`, `16s`)·`#502`(`green → blue`, `16s`) 왕복 배포 `SUCCESS`, `https://enshora.kro.kr/` 실화면 및 `/api/health`·`/api/products`·`/api/live/health`·`/api/video/health` `HTTP 200` 확인 (`admin #270`, `live #257`, `backend #481`도 교체 이후 `SUCCESS` 완료)
  - **데이터 파이프라인 · 모니터링**: Kafka Connect 활성 커넥터 **7/7 `RUNNING`**, `enshora-connect-alert.timer` 정상, Prometheus(`192.168.0.251:9090`) 우리 팀(`team02`) 타겟 **100% UP**
  - **사전 빌드 임시 IP 잔존 전수 검증**: 운영 VM 16대 전체(`/etc`, `/opt/*`, `/var/www`, `/home`, `/root`, `/srv`) 및 Git 저장소(`origin/main`)에서 빌드 임시 IP(`192.168.0.230`·`192.168.0.231` 및 확장 대역 `192.168.0.230~249`) 전수 검색 결과 **0건(16/16 클린)** 확인

---

## 9. 롤백 및 백업 보관 현황

- **기존 레거시 VM 16대 아카이브 및 호스트 정리 완료 (`2026-12-31`)**:
  - 7대 물리 호스트에 전원 OFF 상태로 보존하던 기존 레거시 VM 16대(`181.8 GB`)를 `ovftool --compress=9`로 압축해 Google Drive `mlo-03-p3-team2/vm-legacy-backup/` (`94.66 GB`)에 백업한 뒤, 물리 호스트 SSD에서 안전 삭제해 약 **170+ GB**의 여유 공간을 회수했습니다.
  - **무상태 서비스 (`haproxy-01`, `nginx-01/02`, `fastapi-01/02`, `mediamtx-01`, `gw-01`)**: 필요 시 Google Drive `vm-legacy-backup/`의 `.ova`를 임포트하고 신규 `<이름>-cloud` VM을 종료한 뒤 기동해 롤백할 수 있습니다(동일 IP 충돌 방지를 위해 동시 기동 금지).
  - **상태 저장 서비스 (`db-01`, `testdb-01`, `es-01`, `mongo-01`, `kafka-01`, `master-01`, `worker-01~03`)**: 교체 이후 신규 쓰기가 발생한 상태에서는 구 VM을 그대로 기동하면 **신규 데이터 유실 또는 정합성 불일치**가 발생합니다. 롤백이 필요하면 반드시 쓰기 중단(트래픽 차단) → 신규 VM에서 최종 덤프/스냅샷 추출 → 구 VM 임포트·기동 후 데이터 복원·정합성 검증 절차를 거쳐야 합니다.
- **사전 빌드 OVA 16개 (`31.03 GB`)**: Google Drive `mlo-03-p3-team2/vm-cloud-migration/` 보관.
- **이관 시점 데이터 백업**: `db-01`, `testdb-01`, `es-01`(데이터+keystore), `kafka-01`, `master-01`(NameNode+ZK) 백업본 로컬 보관 (`mongo-01`은 `vm-legacy-backup/mongo-01-legacy.ova`에서 전체 복원 완료).
