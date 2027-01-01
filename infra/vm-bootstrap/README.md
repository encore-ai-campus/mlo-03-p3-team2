# VM 자동 초기 세팅 가이드 (`infra/vm-bootstrap`)

Ubuntu 24.04 Standard Cloud Image(`ubuntu-24.04-server-cloudimg-amd64.ova` / `noble-standard.ova`)를 VMware Workstation에 임포트한 뒤, **Cloud-Init 무인 초기화 + 공통 네트워크·호스트명 세팅 + 역할별 서비스 설치**를 한 번에 자동화하는 스크립트 모음입니다.

> 비밀번호 등 비밀정보는 저장소 파일에 하드코딩하지 않고 실행 시 입력(`$env:VM_PASSWORD`, `-RoleEnv`)으로 전달하며, TLS 인증서 파일은 부트스트랩 후 별도로 복사합니다. 다만 초기 부트스트랩 특성상 `vmrun -gp` 인자를 통해 게스트 비밀번호가 전달되므로 신뢰된 개발/실습 호스트에서만 실행하고, 부트스트랩 이후에는 SSH 키 기반 접속을 권장합니다.

---

## 파일 구성

```text
infra/vm-bootstrap/
├── deploy-cluster.ps1          # [원커맨드] 클러스터 계획·서브넷/DNS 해석·Phase 병렬 스케줄링
├── build-base-ova.ps1          # [골든 이미지] 공식 OVA → 00-common 사전 적용·일반화 → enshora-base.ova 생성
├── invoke-vm-job.ps1           # [내부 워커] 단일 VM 구축 전담 (OVA 임포트·역할 체인·시크릿·헬스체크)
├── inventory.json              # 운영 16대 VM 선언형 인벤토리(IP·호스트·CPU/RAM·역할 체인·헬스체크 정의)
├── bootstrap-vm.ps1            # Windows 호스트 실행용 단일 VM 스크립트 (Cloud-Init 기본, -SkipCommon 지원)
├── 00-common.sh                # 공통 세팅 (NIC 자동 감지 netplan, 호스트명, SSH, 데몬 정리, 공통 CLI 패키지)
├── 01-haproxy.sh               # HAProxy 설치·설정 + deploy 계정
├── 02-nginx.sh                 # Nginx + MinIO 미디어 프록시 기본 (선택: 레거시 SMB 마운트)
├── 03-fastapi.sh               # Python 3.14 (deadsnakes) + 멀티 서비스(user/admin/video) 유닛·디렉터리
├── 04-db.sh                    # MariaDB 서버 + DB/계정·초기 스키마
├── 05-es.sh                    # [선택] Elasticsearch 9.6.0 + analysis-nori 플러그인
├── 06-kafka.sh                 # [선택] Java 17/25 + Kafka 4.4.0 KRaft + Kafbat UI 1.5.1
├── 07-mongo.sh                 # [선택/레거시] MongoDB 8.0
├── 08-minio.sh                 # [선택/VM용] Go + MinIO + 디스크 마운트·systemd
├── 08-minio-win.ps1            # [선택/Windows용] Windows 호스트 네이티브 MinIO(minio.exe) + 작업 스케줄러
├── 09-debezium.sh              # [선택] Debezium 3.8.0.Final MariaDB CDC (`db` / `connect`)
├── 10-kafka-sink-plugins.sh    # [선택] MongoDB Sink(3.2.0) + Confluent ES Sink(16.0.1) 플러그인
├── 11-mediamtx.sh              # [선택] MediaMTX v1.23.0 + systemd
├── 12-hadoop.sh                # [선택] Java 17 + Apache Hadoop 3.4.3 (`master` / `worker` / `gateway`)
├── 13-spark.sh                 # [선택] Apache Spark 4.1.4 + Kafka 커넥터 JAR (`gateway` / `history` / `worker`)
├── 14-hive-metastore.sh        # [선택] Apache Hive Standalone Metastore 4.1.0 (`server` / `client`)
├── 15-zookeeper.sh             # [선택] Apache ZooKeeper 3.9.7
├── 16-node-exporter.sh         # Prometheus Node Exporter (`:9100`, 일반 역할 자동 포함 · 단독 실행 지원)
├── 17-prometheus.sh            # [선택] Prometheus 서버 + Grafana 대시보드
├── 18-grafana.sh               # [선택] Grafana OSS + Prometheus 데이터소스·4계층 대시보드 프로비저닝
├── 19-ids-sensor.sh            # [선택] 패시브 IDS 센서(네이티브 Snort 3 + Fluent Bit → Kafka)
├── reference/                  # [보관] Cloud-Init 실운영 전면 교체 이전 원본 부트스트랩 스크립트
└── README.md
```

---

## 1. 사전 준비 (Ubuntu 24.04 Standard Cloud Image)

- 공식 Ubuntu 24.04 Standard Cloud Image(`https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.ova`, ~551 MB)를 사용합니다.
- `deploy-cluster.ps1`에서 `-BaseOvaPath`를 생략하거나 파일이 없으면 공식 URL에서 `<VmRootDir>\_cache\noble-server-cloudimg-amd64.ova`로 **자동 다운로드 및 `SHA256SUMS` 무결성 검증** 후 재사용합니다.
- `open-vm-tools`가 기본 내장되어 있어 별도 시드 ISO 없이 `bootstrap-vm.ps1`(또는 `deploy-cluster.ps1`)만으로 계정·고정 IP·호스트명이 Cloud-Init `guestinfo`로 자동 초기화됩니다.
- `00-common.sh`가 불필요한 백그라운드 데몬(`multipathd`, `ModemManager`, `udisks2`, `unattended-upgrades`, `fwupd-refresh.timer`)을 끄고 자주 쓰는 공통 CLI 유틸리티를 자동 설치합니다(건너뛰려면 `SKIP_COMMON_PACKAGES=true`).
- 필요 시 `-Cpu`, `-RamMB`, `-SwitchToBridged` 옵션으로 VM 사양과 네트워크 어댑터(`Bridged`)를 자동 반영합니다.

---

## 2. 원커맨드 클러스터 일괄 구축 (`deploy-cluster.ps1`)

아무것도 없는 VMware Workstation 호스트와 Ubuntu 24.04 Cloud OVA(`noble-standard.ova`)만으로 `inventory.json`에 정의된 운영 VM 16대(또는 선택한 일부 VM)를 **OVA 임포트 → Cloud-Init 초기화 → 역할·애드온 순차 설치 → 시크릿 주입 → systemd/포트 헬스체크**까지 무인 실행합니다.

```powershell
# 1) 실행 계획만 사전 확인 (-DryRun, VMware 미변경)
.\infra\vm-bootstrap\deploy-cluster.ps1 -DryRun

# 2) 골든 베이스(enshora-base.ova) 자동 생성 후 전체 16대 초고속 일괄 구축 (추천)
.\infra\vm-bootstrap\deploy-cluster.ps1 `
    -VmRootDir "D:\VMware\enshora" `
    -UseGoldenBase `
    -EnvFile "$env:USERPROFILE\.env" `
    -SecretsDir "D:\enshora-secrets" `
    -MaxParallel 4

# 3) 특정 물리 호스트(예: .161) 담당 VM만 일괄 구축 (운영 Bridged 모드)
.\infra\vm-bootstrap\deploy-cluster.ps1 `
    -BaseOvaPath "D:\vm-cloud-migration\noble-standard.ova" `
    -VmRootDir "D:\VMware\enshora" `
    -HostFilter ".161" `
    -EnvFile "$env:USERPROFILE\.env" `
    -SecretsDir "D:\enshora-secrets" `
    -MaxParallel 2

# 3) 다른 서브넷·DNS 환경(예: 10.20.30.0/24)으로 전체 16대 이식 구축
.\infra\vm-bootstrap\deploy-cluster.ps1 `
    -BaseOvaPath "D:\vm-cloud-migration\noble-standard.ova" `
    -VmRootDir "D:\VMware\enshora-new" `
    -Subnet "10.20.30.0/24" `
    -DnsServers "168.126.63.1,8.8.8.8" `
    -EnvFile "$env:USERPROFILE\.env" `
    -SecretsDir "D:\enshora-secrets" `
    -MaxParallel 3

# 4) 격리 NAT 대역(예: WIN-CKH VMnet8, GW 192.168.0.2)에서 일부 VM 클린 검증
.\infra\vm-bootstrap\deploy-cluster.ps1 `
    -BaseOvaPath "D:\vm-cloud-migration\noble-standard.ova" `
    -VmRootDir "D:\vm-orchestrator-test\vms" `
    -VmNames @("db-01","mongo-01","kafka-01","nginx-01","fastapi-01") `
    -EnvFile "D:\vm-orchestrator-test\test.env" `
    -IpMap @{ "db-01"="192.168.0.241"; "mongo-01"="192.168.0.242"; "kafka-01"="192.168.0.243"; "nginx-01"="192.168.0.244"; "fastapi-01"="192.168.0.245" } `
    -GatewayOverride "192.168.0.2" `
    -NoBridged `
    -MaxParallel 3
```

- `-UseGoldenBase` / `-RebuildGoldenBase`: `<VmRootDir>\_cache\enshora-base.ova`가 없으면 `build-base-ova.ps1`을 자동 1회 실행해 공식 OVA 다운로드·`00-common.sh`(데몬 정리 + 34종 패키지)·일반화(`cloud-init clean`·`machine-id`·`ssh_host_*` 초기화)를 마친 골든 베이스를 생성하고, 16대 복제 시 `SKIP_COMMON_PACKAGES=true`로 공통 패키지 중복 설치를 생략해 구축 속도를 크게 단축합니다.
- `-Subnet` / `-PrefixLength` / `-DnsServers`: 서브넷(`10.20.30.0/24` 또는 `10.20.30`)을 지정하면 16대 VM IP(끝자리 옥텟 유지), 게이트웨이(Bridged `.1` / NAT `.2` 자동 추론), 교차 VM 변수(`DB_IP`·`KAFKA_IP`·`MASTER_IP`·`HADOOP_HOSTS`), `haproxy.cfg` 백엔드 IP까지 일괄 리매핑되며, 지정한 DNS 서버가 Cloud-Init과 `00-common.sh` netplan에 함께 주입됩니다.
- `-NoBridged`: OVA 기본 NIC가 `bridged`여도 임포트 직후 자동으로 `nat`으로 전환합니다.
- `-IpMap`: 테스트 시 운영 IP 대신 임시 IP를 부여하며, `inventory.json`의 `${VM_IP}` 토큰이 자동으로 치환되어 Kafka/Kafbat UI 등에 임시 IP가 정확히 반영됩니다.
- `-SecretsDir`: `authorized_keys`(또는 계정별 `authorized_keys.root`·`authorized_keys.test`·`authorized_keys.hadoop` — Hadoop 5대 `/home/hadoop/.ssh/authorized_keys`에도 팀 공개키 자동 병합), `haproxy/myserver.pem`, `es/elasticsearch.keystore` 등을 선택적으로 자동 복사합니다.
- **안전장치 및 자동 연동**: 기존 `.vmx`가 있으면 기본 차단(`-ForceOverwrite` 명시 시에만 덮어쓰기), 앞 Phase 실패 시 후속 Phase 중단(`-ContinueOnError`로 해제 가능), Hadoop 마스터↔워커 SSH 공개키 배포 및 `known_hosts` 갱신, ES CA → Kafka truststore 자동 전달, 서비스별 기능 헬스체크(`mysql_up 1`, `mongodb_up 1`, Kafbat `ONLINE`, `haproxy -c`)를 내장합니다.

---

## 3. 단일 VM 수동 사용법 (Windows PowerShell)

저장소 루트에서 실행합니다. 먼저 게스트 리눅스 비밀번호를 환경변수에 넣습니다(생략하면 실행 시 프롬프트로 입력).
Windows 기본 실행 정책 때문에 스크립트가 차단되면 `powershell -ExecutionPolicy Bypass -File .\infra\vm-bootstrap\bootstrap-vm.ps1 ...` 형태로 실행하세요.

```powershell
$env:VM_PASSWORD = "<게스트_비밀번호>"
```

### 2-1. 공통 세팅만 실행

`00-common.sh`로 고정 IP·호스트명·SSH·불필요 데몬 정리·공통 CLI 유틸 설치를 먼저 수행할 수 있습니다. `-Role`을 지정하면 `00-common.sh` 실행 후 해당 번호의 역할 스크립트를 이어서 실행합니다.

```powershell
# Ubuntu 24.04 Standard Cloud OVA 최초 부팅 + 공통 세팅
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "D:\VMware\test-01\test-01.vmx" `
    -Ip "192.168.0.175" `
    -VmHostname "test-01" `
    -SwitchToBridged
```

### 2-2. 역할별 설치 예시

**HAProxy (`haproxy-01`)**
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\haproxy-01\haproxy-01.vmx" `
    -Ip "192.168.0.164" `
    -VmHostname "haproxy-01" `
    -Role "haproxy" `
    -AllowRootSsh `
    -SwitchToBridged
```
> Jenkins `sshPublisher`가 `root` 계정으로 배포하는 VM(`haproxy`, `nginx`, `fastapi`)에는 `-AllowRootSsh` 옵션을 함께 지정하세요. (Ubuntu 24.04 기본값이 `PermitRootLogin prohibit-password`이므로 `/etc/ssh/sshd_config.d/00-root-login.conf`로 허용합니다.)
> SSL 인증서(`/etc/haproxy/certs/myserver.pem`)를 복사한 뒤 `cert-list.txt`를 만들고 기동합니다:
> ```bash
> printf '%s\n' /etc/haproxy/certs/myserver.pem > /etc/haproxy/certs/cert-list.txt
> chmod 600 /etc/haproxy/certs/cert-list.txt
> haproxy -c -f /etc/haproxy/haproxy.cfg && systemctl restart haproxy
> ```

**Nginx (`nginx-01` / `nginx-02`, MinIO 미디어 프록시 기본)**
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\nginx-02\nginx-02.vmx" `
    -Ip "192.168.0.166" `
    -VmHostname "nginx-02" `
    -Role "nginx" `
    -AllowRootSsh `
    -SwitchToBridged
```
> 기본 모드(`NGINX_MEDIA_MODE=minio`)에서는 Windows 호스트 2노드 MinIO(`MINIO_UPSTREAM_HOSTS=192.168.0.161:9000,192.168.0.162:9000`, `MINIO_MEDIA_BUCKET=enshora-media`)로 `/media/replays/`, `/media/live-loops/`, `/media/products/`, `/media/clips/`를 프록시하고 `/var/cache/nginx/minio`를 생성합니다. 레거시 SMB 마운트가 필요하면 `NGINX_MEDIA_MODE=smb`와 `SHORTS_SMB_HOST`/`SMB_USER`/`SMB_PASSWORD`를 전달하세요.

**FastAPI (`fastapi-01` / `fastapi-02`, 실운영 멀티 서비스 기본)**
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\fastapi-01\fastapi-01.vmx" `
    -Ip "192.168.0.167" `
    -VmHostname "fastapi-01" `
    -Role "fastapi" `
    -AllowRootSsh `
    -SwitchToBridged
```
> 기본 모드(`FASTAPI_MODE=multi`)에서는 실운영 `fastapi-01`/`fastapi-02`와 동일하게 `user` (`:8000`, `enshora-backend.service`), `admin` (`:8100`, `enshora-admin` 계정 + `enshora-admin.service`·`enshora-admin-lists.service`·`enshora-admin-realtime.service`), `video` (`:8200`, `enshora-video.service`·`enshora-video-broadcast-sync.service`) 디렉터리와 systemd 유닛 6종을 일괄 준비합니다. 단일 서비스만 필요하면 `FASTAPI_MODE=single`과 `APP_ROOT`/`APP_PORT`/`APP_MODULE`/`SERVICE_NAME`을 지정하세요.

**MariaDB (`db-01`)**
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\DB\DB.vmx" `
    -Ip "192.168.0.169" `
    -VmHostname "db-01" `
    -Role "db" `
    -RoleEnv @{
        DB_NAME     = "enshora"
        DB_USER     = "team"
        DB_PASSWORD = "<DB_비밀번호>"
    } `
    -SwitchToBridged
```
> `-Role "db"` 실행 시 `backend/user/sql/001_schema.sql`이 함께 전송되어, 대상 DB가 비어 있을 때만 과거 공용 DB 테이블을 자동 생성합니다(기존 테이블이 있으면 보존하고 건너뜀). `002_demo_seed.sql`은 테스트 전용이므로 운영 DB에는 자동 적용하지 않습니다.
> 위 6대는 웹·API·DB 구성 예시입니다. 현재 4개 서비스의 전체 배치는 [VM 배치표](../../docs/08-infra-hardware.md)를, 서비스별 DB 구축은 [DB 초기화 안내](../../scripts/db/README.md)를 따릅니다.

**MediaMTX + Live API (`mediamtx-01`)**
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\mediamtx-01\mediamtx-01.vmx" `
    -Ip "192.168.0.173" `
    -VmHostname "mediamtx-01" `
    -Role "mediamtx" `
    -AllowRootSsh `
    -Cpu 1 -RamMB 4096 `
    -SwitchToBridged
```
> `infra/mediamtx/`의 설정·systemd 유닛과 함께, 기본값(`INSTALL_LIVE_API=true`)으로 `ffmpeg`, `mediamtx:mediamtx` 소유 `/var/lib/mediamtx/recordings`, `enshora-live` 시스템 계정·Python 3.14·`/srv/fastapi-live/releases`·Live systemd 유닛 3종(`enshora-live.service`, `enshora-live-product-sync.service`, `enshora-live-recorder.service`)을 함께 구성합니다. `MINIO_ACCESS_KEY`·`MINIO_SECRET_KEY`를 `-RoleEnv`로 전달하면 `/etc/enshora-live-recorder.env`(`chmod 600`)가 자동 생성되며, 생략 시 녹화 업로더 기동 전 별도로 작성해야 합니다. WHIP·WHEP은 `8889/TCP`, 영상은 `8189/UDP`, Live API는 `8000/TCP`를 사용합니다.

> **공통 모니터링 Exporter 및 `root` SSH 안내**: `bootstrap-vm.ps1`에서 `node-exporter`·`prometheus`·`grafana`를 제외한 `-Role`을 지정하면 역할 스크립트 실행 뒤 `16-node-exporter.sh`(`:9100`)가 최소 환경변수로 자동 실행됩니다(`-SkipNodeExporter`로 생략 가능). 또한 `04-db.sh`(`mysqld_exporter` `:9104`), `05-es.sh`(`elasticsearch_exporter` `:9114`, 기동 시 `ES_PASSWORD` 필수), `06-kafka.sh`(`kafka_exporter` `:9308`, 기본 `KAFKA_DATA_DIR=/var/lib/kafka`), `07-mongo.sh`(`mongodb_exporter` `:9216`, 인증 모드 시 `MONGO_USER`/`MONGO_PASSWORD` 자동 반영)는 기본값(`INSTALL_EXPORTER=true`)으로 각 서비스 Exporter를 설치합니다. Cloud-Init VM에서 `root` 비밀번호가 필요한 경우 `-AllowRootSsh`와 함께 `-RootPassword`(또는 `$env:ROOT_PASSWORD`)를 명시적으로 전달하세요. 전체 교체 이력과 실측 결과는 [docs/09-vm-cloud-migration.md](../../docs/09-vm-cloud-migration.md)를 참고하세요.

**MinIO (`minio-01` ~ `minio-02`, 2노드 분산 오브젝트 스토리지)**
```powershell
# 사전 준비: VMware Workstation에서 각 MinIO VM에 저장소용 HDD(/dev/sdb)를 추가한 뒤 2대에 각각 실행
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\minio-01\minio-01.vmx" `
    -Ip "192.168.0.181" `
    -VmHostname "minio-01" `
    -Role "minio" `
    -RoleEnv @{
        MINIO_ROOT_USER     = "admin"
        MINIO_ROOT_PASSWORD = "<MinIO_관리자_비밀번호>"
        MINIO_VOLUMES       = "http://192.168.0.18{1...2}:9000/mnt/data-01"
    } `
    -SwitchToBridged
```
> 추가 디스크(`/dev/sdb`) 자동 SCSI 재스캔·파티션(`sfdisk`)·파일시스템(`ext4`, 기존 데이터 있으면 포맷 생략)·`/mnt/data-01` 마운트 및 `/etc/fstab` UUID 영구 등록, `/etc/default/minio`(`chmod 600`), `minio.service` 등록까지 한 번에 처리합니다.
> 디스크 경로·마운트 경로·포트 옵션은 `MINIO_DISK`(기본 `/dev/sdb`), `MINIO_MOUNT_DIR`(기본 `/mnt/data-01`), `MINIO_FS_TYPE`(기본 `ext4`), `MINIO_OPTS`(기본 `--address :9000 --console-address :9001`)로 변경할 수 있습니다. `MINIO_VOLUMES`를 생략하면 단일 노드(`${MINIO_MOUNT_DIR}`)로 설정됩니다.

**MinIO Windows 호스트 직접 설치 (`08-minio-win.ps1`, 2대 구성)**
```powershell
# Windows 호스트 PC 2대에서 각각 관리자 PowerShell로 실행 (Git Bash 불필요)
powershell -ExecutionPolicy Bypass -File .\infra\vm-bootstrap\08-minio-win.ps1 `
    -RootUser "admin" `
    -RootPassword "<MinIO_관리자_비밀번호>" `
    -DataDirs @("C:\enshora\minio\data-01", "C:\enshora\minio\data-02") `
    -Volumes "http://192.168.0.16{1...2}:9000/C:/enshora/minio/data-0{1...2}"
```
> 순수 PowerShell 스크립트로 `C:\enshora\minio` Defender 실시간 검사 예외 등록 → 포터블 Go 자동 다운로드 → 네이티브 `minio.exe` 빌드(`C:\enshora\minio\minio.exe`), `start-minio.cmd` 생성(관리자 권한 시 `SYSTEM`/`Administrators` 전용 권한 적용), Windows 방화벽 TCP `9000`/`9001` 개방, 작업 스케줄러(`Enshora-MinIO`, 부팅 시 `SYSTEM` 자동 실행) 등록 및 즉시 실행까지 처리합니다.
> 2대 분산 구성에서 MinIO Erasure Coding(최소 드라이브 4개)을 충족하기 위해 각 Windows PC에 폴더 2개(`data-01`, `data-02`)를 생성합니다.

---

## 3. 리눅스 VM 내부에서 직접 실행하는 경우

VM 콘솔이나 SSH로 들어간 상태에서 스크립트만 따로 실행할 수도 있습니다. (전제: Ubuntu 24.04, `sudo` 가능 계정, `haproxy`/`nginx` 역할에서 저장소 설정 스냅샷을 반영하려면 각각 `/tmp/vm-bootstrap/haproxy.cfg` 또는 `/tmp/vm-bootstrap/{nginx.conf,default}`를 미리 복사해 두어야 합니다.)

```bash
sudo su - root
# Jenkins 배포 대상 VM이면 ALLOW_ROOT_SSH=true 를 함께 지정
ALLOW_ROOT_SSH=true bash 00-common.sh 192.168.0.167 fastapi-01 192.168.0.1
bash 03-fastapi.sh
```

### 3-1. Debezium MariaDB CDC 준비

- `db-01` (`192.168.0.169`)에서는 MariaDB 설치 후 `sudo bash 09-debezium.sh db`로 binlog와 권한을 설정합니다. 필요한 경우에만 MariaDB를 재시작하므로 운영 서버에서는 작업 시간에 실행합니다. 신규 계정 비밀번호는 `DEBEZIUM_DB_PASSWORD` 환경변수 또는 대화형 프롬프트로 입력하고 기존 계정 비밀번호는 유지합니다. Kafka 서버 주소가 바뀌면 `DEBEZIUM_KAFKA_IP`를 지정합니다.
- 새 `kafka-01`에서는 `06-kafka.sh`로 Kafka 4.4.0을 설치·설정한 뒤 `sudo bash 09-debezium.sh connect`를 실행합니다. Windows에서는 Kafka가 설치된 VM에 `-Role debezium`을 지정할 수 있습니다. 기본 브로커 주소는 `VM_IP:9092` 또는 `127.0.0.1:9092`이며 `KAFKA_BOOTSTRAP_SERVERS`로 지정할 수 있습니다.
- 기존 ZooKeeper 모드 Kafka를 전환할 때는 토픽·오프셋을 확인하고 데이터가 있으면 Kafka의 ZooKeeper → KRaft 마이그레이션을 먼저 진행합니다. `06-kafka.sh`는 새 설치용으로 기존 설정을 다시 작성합니다.
- Connect REST는 Kafka 서버의 `0.0.0.0:8083`에서 응답합니다(`rest.advertised.host.name`은 `VM_IP` 자동 반영). `systemctl status kafka-connect`와 `curl -fsS http://<KAFKA_IP>:8083/connector-plugins`로 확인합니다.
- 실제 CDC를 시작하려면 캡처 대상 DB·테이블과 토픽 접두사를 정하고 MariaDB 커넥터를 별도로 등록합니다. 설치 스크립트는 Connect 워커와 플러그인까지 준비합니다.

### 3-2. Kafka Connect Sink 플러그인 설치 (MongoDB + Elasticsearch 9.x)

- `09-debezium.sh connect`가 끝난 `kafka-01`에서 `sudo bash 10-kafka-sink-plugins.sh`를 실행하면 **MongoDB 공식 Sink Connector (`3.2.0`)**와 **Confluent Elasticsearch Sink Connector (`16.0.1`, ES 8.x/9.x 공식 지원)**를 `/etc/kafka/plugins/sink-plugins`에 설치하고 `plugin.path` 반영 후 `kafka-connect` 재기동·등록 확인까지 수행합니다.
- Windows에서는 `-Role kafka-sink`로 실행할 수 있으며, `kafka-01` RAM을 6 GB로 증설한 경우 `CONNECT_HEAP_OPTS="-Xms512m -Xmx1536m"`를 함께 전달해 Connect JVM 힙을 확장할 수 있습니다.
- ES Sink가 HTTPS(`es-truststore.jks`)를 사용하는 경우 `es-01`의 `/etc/elasticsearch/certs/http_ca.crt`를 복사한 뒤 `ES_CA_CERT_PATH`와 `ES_TRUSTSTORE_PASSWORD`를 전달하면 `/etc/kafka/config/es-truststore.jks`가 자동 생성됩니다.
- MariaDB(`db-01`)를 덤프 복원으로 새 VM에 교체해 binlog 포지션이 초기화된 경우, 각 Debezium Source 커넥터는 `snapshot.mode=no_data`로 설정한 뒤 `PUT /connectors/<name>/stop` → `DELETE /connectors/<name>/offsets` → `PUT /connectors/<name>/resume` 순서로 오프셋을 리셋해야 중복 스냅샷 없이 현재 binlog부터 CDC를 재개할 수 있습니다.

### 3-3. Hadoop 단일 마스터 + 워커 증설형 클러스터 (`12-hadoop.sh`)

기본값은 `Hadoop 3.4.3`, `Java 17`, `hadoop` 계정, `/opt/hadoop`, `/data/hadoop`, `fs.defaultFS=hdfs://<마스터>:9000`, `dfs.replication=2`, `dfs.blocksize=64MB`, YARN `3072MB / 2 vcores`, `maximum-am-resource-percent=0.5`이며, 환경변수(`HADOOP_VERSION`, `HDFS_RPC_PORT`, `YARN_NM_MEMORY_MB`, `YARN_AM_MAX_PERCENT` 등)로 변경할 수 있습니다. 워커 1대 기본 구성 후 필요한 만큼 `add-worker`로 확장하는 방식입니다.

1. **마스터 1대 먼저 설치 (`hadoop-master`)**
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\master-01\master-01.vmx" `
    -Ip "192.168.0.182" `
    -VmHostname "master-01" `
    -Role "hadoop-master" `
    -Cpu 2 -RamMB 4096 `
    -SwitchToBridged
```
> 완료 로그 마지막에 출력되는 `HADOOP_MASTER_PUBKEY` 문자열을 복사해 워커 설치 시 전달합니다.

2. **워커 추가 (`hadoop-worker`, 필요한 대수만큼 반복)**
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\worker-01\worker-01.vmx" `
    -Ip "192.168.0.183" `
    -VmHostname "worker-01" `
    -Role "hadoop-worker" `
    -RoleEnv @{
        HADOOP_MASTER_HOST   = "master-01"
        HADOOP_MASTER_IP     = "192.168.0.182"
        HADOOP_MASTER_PUBKEY = "<마스터에서_출력된_ssh-ed25519_공개키>"
    } `
    -Cpu 2 -RamMB 4096 `
    -SwitchToBridged
```

3. **마스터에서 새 워커를 클러스터에 합류 (`add-worker`)**
```bash
# master-01에서 실행 (/etc/hosts·workers 등록 → 설정 scp 동기화 → 워커 DataNode/NodeManager 기동)
sudo hadoop-cluster-ctl add-worker worker-01 192.168.0.183
# 필요 시 워커를 추가할 때마다 반복 실행 (예: worker-02, worker-03 ...)
# sudo hadoop-cluster-ctl add-worker worker-02 192.168.0.184

# 전체 클러스터 재기동/확인 시
su - hadoop -c "stop-all.sh && start-all.sh"
su - hadoop -c "hdfs dfsadmin -report"
```

4. **게이트웨이 클라이언트 추가 (`hadoop-gateway`, 선택)**
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\gw-01\gw-01.vmx" `
    -Ip "192.168.0.181" `
    -VmHostname "gw-01" `
    -Role "hadoop-gateway" `
    -RoleEnv @{
        HADOOP_MASTER_HOST = "master-01"
        HADOOP_MASTER_IP   = "192.168.0.182"
        HADOOP_HOSTS       = "worker-01:192.168.0.183" # 워커 추가 시 쉼표로 확장
    } `
    -Cpu 2 -RamMB 2048 `
    -SwitchToBridged
```
> 게이트웨이 노드는 데몬을 띄우지 않고 `hdfs`·`yarn` 클라이언트(추후 `spark-submit`·`trino` CLI 확장)만 제공합니다.

### 3-4. Spark 4.1.4 (YARN 연동 · History Server · 외부 셔플 서비스, `13-spark.sh`)

`12-hadoop.sh`로 HDFS/YARN 클러스터가 구성된 VM들에 역할별로 실행합니다(`core-site.xml`의 `fs.defaultFS`를 자동 감지).

1. **워커 외부 셔플 서비스 (`spark-worker`, 포트 `7337`)** — 모든 워커 VM에 실행
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\hadoop-worker-01\hadoop-worker-01.vmx" `
    -Ip "192.168.0.183" `
    -VmHostname "worker-01" `
    -Role "spark-worker"
```
2. **History Server (`spark-history`, 포트 `18080`)** — 마스터(또는 전용 노드)에 실행
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\hadoop-master-01\hadoop-master-01.vmx" `
    -Ip "192.168.0.182" `
    -VmHostname "master-01" `
    -Role "spark-history"
```
3. **게이트웨이 클라이언트 (`spark-gateway`)** — `gw-01`에 실행 (`spark-defaults.conf` + 공식 Kafka 커넥터 JAR 포함 HDFS `/apps/spark-jars.zip` 업로드)
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\hadoop-gw-01\hadoop-gw-01.vmx" `
    -Ip "192.168.0.181" `
    -VmHostname "gw-01" `
    -Role "spark-gateway"
```
> `13-spark.sh gateway` 실행 시 Apache Spark 공식 Kafka 커넥터(`spark-sql-kafka-0-10_2.13:4.1.4`, `spark-token-provider-kafka-0-10_2.13:4.1.4`, `kafka-clients:3.9.1`, `commons-pool2:2.12.1`)가 `/opt/spark/jars/`에 함께 설치되어 HDFS `/apps/spark-jars.zip`에 포함됩니다(`--packages` 없이 YARN에서 `format("kafka")` 바로 사용 가능). 이미 구축된 `gw-01`에 커넥터를 추가해 아카이브를 갱신할 때는 `sudo SPARK_FORCE_ARCHIVE=true bash 13-spark.sh gateway`를 실행합니다.

### 3-5. Hive Standalone Metastore 4.1.0 + Spark 연동 (`14-hive-metastore.sh`)

`gw-01`에 Hive Standalone Metastore 4.1.0(`:9083`)을 구성해 기존 MariaDB(`db-01`, `192.168.0.169:3306`의 `metastore` DB)에 연결하고, `gw-01` Spark 클라이언트(`hive-site.xml`, `spark-defaults.conf`)를 연동합니다.

1. **Metastore 서버 (`hive-metastore`, 포트 `9083`)** — `gw-01`에 실행 (`HIVE_DB_PASSWORD` 필수)
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\hadoop-gw-01\hadoop-gw-01.vmx" `
    -Ip "192.168.0.181" `
    -VmHostname "gw-01" `
    -Role "hive-metastore" `
    -RoleEnv @{
        HIVE_DB_HOST     = "192.168.0.169"
        HIVE_DB_PASSWORD = "<메타스토어_DB_비밀번호>"
    }
```
> 외부 MariaDB(`db-01`)를 사용할 경우 대상 DB(`metastore`)·계정·권한을 사전에 생성해 두고 `HIVE_DB_HOST`에 외부 IP를 전달하면 로컬 MariaDB 설치를 생략하고 해당 DB에 연결합니다(`HIVE_DB_HOST`를 생략하면 `127.0.0.1` 로컬 MariaDB를 자동 설치). 설치 완료 시 HDFS `/warehouse` 생성 및 `/apps/hive-metastore-lib/*.jar` 업로드까지 자동 수행합니다.

2. **Spark 클라이언트 연동 (`spark-hive`)** — `gw-01`에 실행
```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\hadoop-gw-01\hadoop-gw-01.vmx" `
    -Ip "192.168.0.181" `
    -VmHostname "gw-01" `
    -Role "spark-hive" `
    -RoleEnv @{ HIVE_METASTORE_HOST = "gw-01" }
```

### 3-6. Apache ZooKeeper 3.9.7 (`15-zookeeper.sh`)

`master-01`에 ZooKeeper 3.9.7(`:2181`, `zookeeper.service`)을 설치합니다. 기본값은 단일 마스터(`standalone`) 모드이며, 추후 3대 앙상블 확장 시 `ZK_MYID`·`ZK_SERVERS` 환경변수를 전달해 전환할 수 있습니다.

```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\hadoop-master-01\hadoop-master-01.vmx" `
    -Ip "192.168.0.182" `
    -VmHostname "master-01" `
    -RamMB 4096 `
    -Role "zookeeper"
```

### 3-7. Prometheus Node Exporter (`16-node-exporter.sh`)

모니터링 대상 Linux VM에 `prometheus-node-exporter`(`:9100`)를 설치·기동해 공유 Prometheus(`192.168.0.251:9090`)가 메트릭을 수집할 수 있도록 준비합니다. `ufw`가 활성화된 경우 `PROMETHEUS_SERVER_IP`(기본 `192.168.0.251`)에서 포트 접근을 자동 허용합니다.

```powershell
.\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\hadoop-gw-01\hadoop-gw-01.vmx" `
    -Ip "192.168.0.181" `
    -VmHostname "gw-01" `
    -Role "node-exporter"
```

> 이미 운영 중인 VM에 네트워크 재설정(`00-common.sh`) 없이 추가할 때는 VM 내부에서 `sudo bash 16-node-exporter.sh`를 실행하세요(`bootstrap-vm.ps1`은 `00-common.sh`를 함께 실행합니다). 포트나 추가 옵션은 `NODE_EXPORTER_PORT`(기본 `9100`), `NODE_EXPORTER_LISTEN_ADDR`(기본 `:9100`), `PROMETHEUS_SERVER_IP`(기본 `192.168.0.251`, 빈 값 지정 시 전체 허용), `NODE_EXPORTER_EXTRA_ARGS` 환경변수로 조정할 수 있습니다. 타깃 등록 목록은 [infra/monitoring/prometheus/README.md](../monitoring/prometheus/README.md)를 참고하세요.

### 3-8. 패시브 IDS 센서 — Snort 3 + Fluent Bit (`19-ids-sensor.sh`)

`haproxy-01`(`192.168.0.164`)에 Docker 없이 네이티브 Snort 3(`3.13.3.0`, 패시브 `afpacket`)와 공식 APT Fluent Bit을 설치해, 백엔드 4개 FastAPI(`8000, 8100, 8200`) 평문 HTTP 탐지 알림(`alert`)과 연결 요약(`conn`)을 Kafka `enshora.security.network.v1`로 실시간 전송합니다.

```bash
# 1) kafka-01(.180)에서 보안 토픽 생성
bash infra/kafka/create-topics.sh security

# 2) 이미 운영 중인 haproxy-01(.164) 내부에서 실행 (네트워크 재설정 없이 추가)
sudo bash infra/vm-bootstrap/19-ids-sensor.sh
```

> 초기 네이티브 빌드(`libdaq 3.0.29` + `snort3 3.13.3.0`)는 2 GB RAM VM 기준 임시 스왑을 자동 생성해 약 15~20분 소요되며, 설치 완료 후 재실행 시 빌드를 건너뜁니다. 인터페이스·브로커·토픽은 `SNORT_IFACE`, `KAFKA_BOOTSTRAP_SERVERS`(기본 `192.168.0.180:9092`), `KAFKA_IDS_TOPIC`(기본 `enshora.security.network.v1`), `SENSOR_NAME`(기본 호스트명)으로 조정할 수 있습니다. 새 VM 부트스트랩에서는 `bootstrap-vm.ps1 -Role "ids-sensor"`로 실행할 수 있습니다.

---

## 4. 공통 세팅(`00-common.sh`) 동작 내용

팀원이 수동으로 진행하는 절차와 완전히 동일합니다.

1. `/etc/netplan/50-cloud-init.yaml`에 고정 IP(`192.168.0.?/24`)와 게이트웨이(`192.168.0.1`) 작성 후 `netplan apply`
2. `/etc/hostname`에 역할명(예: `fastapi-01`) 기록 및 `hostname` 즉시 반영
3. `systemctl enable --now ssh`로 SSH 접속 활성화 (`-AllowRootSsh` 또는 `ALLOW_ROOT_SSH=true` 지정 시 `/etc/ssh/sshd_config.d/00-root-login.conf`에 `PermitRootLogin yes`, `PasswordAuthentication yes` 추가 후 `sshd -t && systemctl reload ssh` 적용; 이후 옵션 없이 재실행해도 기존 파일은 유지됨)

---

## 5. 스펙 조정 옵션 (`-Cpu`, `-RamMB`)

기본 Cloud Image는 `1~2 vCPU / 2 GB RAM` 수준입니다. ES·Kafka·영상 전용 FastAPI처럼 메모리가 더 필요한 VM은 실행 시 `-Cpu`, `-RamMB` 옵션을 함께 넘기면 자동으로 `.vmx`에 반영됩니다.

> **실전 팁 (설치 속도 향상)**: 패키지 설치 중에는 `-Cpu 4 -RamMB 4096`처럼 스펙을 높여 빠르게 부트스트랩한 뒤, 설치 완료 후 VM을 정상 종료하고 운영 스펙(16 GB 호스트당 2대 기준 총 6 GB: `nginx`·`haproxy` 2C/2GB + `fastapi`·`db` 2C/4GB)으로 낮춰 재기동하면 Windows 호스트 여유 메모리를 충분히 확보할 수 있습니다.

```powershell
powershell -ExecutionPolicy Bypass -File .\infra\vm-bootstrap\bootstrap-vm.ps1 `
    -VmxPath "...\es-01\es-01.vmx" `
    -Ip "192.168.0.170" `
    -VmHostname "es-01" `
    -Role "es" `
    -Cpu 2 -RamMB 4096 `
    -SwitchToBridged
```

---

## 6. 트러블슈팅

| 증상 / 원인 | 해결 방법 (스크립트 반영 완료) |
|---|---|
| **PowerShell 실행 정책 차단** (`이 시스템에서 스크립트를 실행할 수 없으므로...`) | `powershell -ExecutionPolicy Bypass -File .\infra\vm-bootstrap\bootstrap-vm.ps1 ...`로 실행합니다. |
| **기본 OVF가 NAT + `192.168.100.204` + SSH 꺼짐 상태** | `-SwitchToBridged`로 `ethernet0.connectionType = "bridged"`를 자동 적용하고, `00-common.sh`에서 netplan·`/etc/hostname`·`systemctl enable --now ssh`를 한 번에 처리합니다. |
| **`mongod` 기동 직후 `ECONNREFUSED 127.0.0.1:27017`** | `07-mongo.sh`에 최대 20회(1초 간격) 응답 대기 루프와 최종 실패 검사를 추가했습니다. |
| **Kafka 공식 다운로드 서버 접속 지연·실패** | `06-kafka.sh`가 `downloads.apache.org` 다운로드 실패 시(`--timeout=10 --tries=2`) `archive.apache.org`에서 자동 대체 다운로드합니다. |
| **비대화형 `apt` 설치 중 `debconf` 경고/멈춤** | 모든 역할 스크립트에 `DEBIAN_FRONTEND=noninteractive`를 적용했습니다. |
| **PowerShell `Start-Job`으로 병렬 실행 후 VM이 꺼지는 현상** | `Start-Job` 종료 시 하위 `vmware-vmx` 프로세스가 함께 종료될 수 있으므로, 운영 VM 부팅은 일반 PowerShell에서 직접 실행하세요. |
| **FastAPI VM 디스크 부족 (`/srv/fastapi/releases` 누적)** | Jenkins 배포마다 `.venv` 포함 릴리스 폴더가 누적되므로 주기적으로 `current` 외 최근 2~3개만 남기고 정리합니다. |
| **Windows `git` 체크아웃 시 `.sh`/설정 파일 CRLF 오류** | `.gitattributes`에 `eol=lf`를 고정하고 `bootstrap-vm.ps1`에서 게스트 전달 명령과 설정 파일의 `\r`을 자동 제거합니다. |
| **Jenkins 배포 시 `Auth fail for methods 'publickey,password'`** | Ubuntu 24.04 기본값(`PermitRootLogin prohibit-password`)과 `sshd`의 선매칭(first-match) 규칙 때문입니다. Jenkins 배포 대상 VM(`haproxy`/`nginx`/`fastapi`)은 `-AllowRootSsh` 옵션을 지정하거나 `/etc/ssh/sshd_config.d/00-root-login.conf`에 `PermitRootLogin yes`·`PasswordAuthentication yes` 작성 후 `sshd -t && systemctl reload ssh`를 실행합니다(`root` 비밀번호가 설정되어 있어야 함). |
| **호스트 재부팅 후 새 VM이 자동 시작되지 않음** | 관리자 PowerShell에서 `bootstrap-vm.ps1` 실행 시 `-AutoStart`(`-AutoStartOrder` 선택) 옵션을 주거나, `VmwareAutostartService`(`StartupType=Automatic`)가 참조하는 `C:\ProgramData\VMware\VMware Workstation\vmautostart.xml`에 새 `.vmx` 경로를 반영해 주세요. |
| **호스트 Wi-Fi → 유선랜 전환 후 Bridged VM 통신 끊김** | VMware `VMnet0` 브리지가 기존 Wi-Fi 어댑터에 묶여 있을 수 있습니다. 호스트 관리자 PowerShell에서 `Wi-Fi`·`Bluetooth`의 `vmware_bridge` 바인딩을 끄고(`Get-NetAdapterBinding -ComponentID vmware_bridge \| Where-Object { $_.Name -match 'Wi-Fi\|Bluetooth' } \| Disable-NetAdapterBinding -ComponentID vmware_bridge -Confirm:$false`) `Restart-Service VMnetBridge`를 실행하면 VM 재부팅 없이 유선랜으로 즉시 복구됩니다. |
| **신규 VM 초기 Jenkins 배포 시 `Select Target` 503 / 라벨 스킵** | 초기 빈 상태에서는 `/api/health`가 503을 반환하거나 최신 커밋에 배포 라벨이 없을 수 있습니다. Jenkins **Replay**에서 `env.SHOULD_DEPLOY = 'true'`로 변경하고, 백엔드 1차 콜드 스타트는 `Select Target` 스테이지 본문 전체(`curl` 조회·`color` 검증·`env.TARGET` 계산)를 임시로 `env.TARGET = 'blue'` 한 줄로 대체해 배포한 뒤, 2차 실행부터 원래 자동 감지로 나머지 슬롯을 채워 주세요. |

