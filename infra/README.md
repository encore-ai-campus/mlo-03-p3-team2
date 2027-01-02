# Enshora 인프라 안내 (`infra/`)

이 폴더는 VM 초기 세팅부터 네트워크·미디어 설정, Jenkins 블루-그린 배포 파이프라인까지 Enshora 인프라 구성 요소를 모아 둔 곳입니다.

> `infra/` 하위 폴더명은 Jenkins Pipeline Script Path(`infra/jenkins/*/Jenkinsfile`), `bootstrap-vm.ps1`, `.gitattributes` 등이 직접 참조하므로 경로 안정성을 위해 컴포넌트 이름 그대로 유지합니다. 아래 번호 순서대로 살펴보면 전체 인프라를 처음부터 끝까지 구축·운영할 수 있습니다.

---

## 구축·운영 순서

1. **[1단계: VM 초기 세팅 (`vm-bootstrap/`)](vm-bootstrap/README.md)**
   - 기본 VM 이미지(`basevm.ovf`) 임포트 후 `00-common.sh`(고정 IP·호스트명·SSH)와 `01-haproxy.sh` ~ `19-ids-sensor.sh`(및 Windows용 `08-minio-win.ps1`)로 역할별 서비스를 자동 설치·설정합니다.
   - Windows 호스트에서 [bootstrap-vm.ps1](vm-bootstrap/bootstrap-vm.ps1)로 실행하거나, 리눅스 VM 내부에서 셸 스크립트를 직접 실행할 수 있습니다.
2. **2단계: 네트워크 · 웹 · 미디어 · 모니터링 설정**
   - [Prometheus](monitoring/prometheus/README.md)와 [Grafana](monitoring/grafana/README.md)로 장애를 감지하고 Discord에 알립니다. 자동 복구 정책은 미정입니다.
   - **[haproxy/](haproxy/haproxy.cfg)**: HTTPS 종단 및 `/api/{admin,video,live}/*` ↔ `user`·프론트엔드 Blue/Green 맵 라우팅 설정 스냅샷 (`01-haproxy.sh`가 자동 반영)
   - **[nginx/](nginx/nginx.conf)**: 프론트엔드 정적 파일, MinIO 다시보기·상시 라이브 프록시 및 쇼츠 SMB 마운트 서빙 설정 스냅샷 ([sites-available/default](nginx/sites-available/default), `02-nginx.sh`가 자동 반영)
   - **[mediamtx/](mediamtx/mediamtx.yml)**: 라이브 WebRTC 송출(WHIP)·시청(WHEP)·자동 녹화 설정 및 systemd 유닛 ([mediamtx.service](mediamtx/mediamtx.service))
   - **[monitoring/prometheus/](monitoring/prometheus/README.md)**: Prometheus 수집 타깃 설정
3. **[3단계: CI/CD 블루-그린 배포 (`jenkins/`)](jenkins/README.md)**
   - GitHub `main` 머지 시 배포 라벨(`backend`·`frontend`·`admin`·`video`·`live`)을 감지해 비활성 슬롯에 배포하고 [switch.sh](jenkins/switch.sh)로 HAProxy 트래픽을 무중단 전환합니다(`live`는 단독 서버 배포).
   - 파이프라인: [backend](jenkins/backend/Jenkinsfile) · [admin](jenkins/admin/Jenkinsfile) · [video](jenkins/video/Jenkinsfile) · [live](jenkins/live/Jenkinsfile) · [frontend](jenkins/frontend/Jenkinsfile)

---

## 폴더 구조

```text
infra/
├── README.md                 # 이 안내 문서
├── vm-bootstrap/             # 1단계: VM 자동 초기 세팅 (00-common.sh ~ 19-ids-sensor.sh, 08-minio-win.ps1)
├── haproxy/                  # 2단계: HAProxy 블루-그린 라우팅 설정 스냅샷
├── nginx/                    # 2단계: Nginx 정적·MinIO·쇼츠 미디어 설정 스냅샷
├── mediamtx/                 # 2단계: MediaMTX WebRTC 송출·시청·녹화 설정 및 systemd 유닛
├── kafka/                    # Kafka 토픽 생성 스크립트 (create-topics.sh)
├── monitoring/               # Prometheus·Grafana 모니터링 설정
├── security/                 # 패시브 IDS(Snort 3 + Fluent Bit) 설정 스냅샷
└── jenkins/                  # 3단계: 5개 서비스별 Jenkins 배포 파이프라인 및 switch.sh
```

---

## 서버 구성 및 IP 맵 (`192.168.0.161 ~ .200`, 총 40개 할당)

> 팀 고정 IP 대역 `192.168.0.161 ~ .200`(40개) 중 현재 **19개 사용 중**(`.161 ~ .173`, `.180 ~ .185`), **21개 여유**(`.174 ~ .179` 6개, `.186 ~ .200` 15개)입니다. 물리 호스트 여유 자원 실측은 [docs/08-infra-hardware.md](../docs/08-infra-hardware.md)를 참고하세요.

| 구분 | 호스트명 | IP | 역할 / 포트 | 부트스트랩 역할 |
| --- | --- | --- | --- | --- |
| 엣지 | `haproxy-01` | `192.168.0.164` | HAProxy (`:80`/`:443`) | `01-haproxy.sh` |
| 라이브 | `mediamtx-01` | `192.168.0.173` | MediaMTX (`:8889`/TCP, `:8189`/UDP), `live` (`:8000`) | `11-mediamtx.sh`, `03-fastapi.sh` (옵션 지정) |
| 웹 (Blue/Green) | `nginx-01` / `nginx-02` | `192.168.0.165` / `.166` | Nginx (`:80`), 프론트엔드 정적 파일 · 쇼츠 SMB 서빙 | `02-nginx.sh` |
| API (Blue/Green) | `fastapi-01` / `fastapi-02` | `192.168.0.167` / `.168` | `user` (`:8000`), `admin` (`:8100`), `video` (`:8200`) — 서비스별 독립 `.venv` 운영 | `03-fastapi.sh` |
| 운영 DB | `db-01` | `192.168.0.169` | MariaDB 10.11 (`:3306`, `enshora_user`·`enshora_admin`·`enshora_video`·`enshora_live` 논리 DB) | `04-db.sh` |
| 테스트 DB | `testdb-01` | `192.168.0.171` | MariaDB 10.11 (`:3306`, 테스트·시드 전용) | `04-db.sh` |
| 검색 | `es-01` | `192.168.0.170` | Elasticsearch 9.6.0 (`:9200`, `analysis-nori` 단독) | `05-es.sh` |
| 문서 DB | `mongo-01` | `192.168.0.172` | MongoDB 8.0 (`:27017`) | `07-mongo.sh` |
| 메시징 · CDC | `kafka-01` | `192.168.0.180` | Kafka 4.4.0 KRaft (`:9092`), Kafbat UI (`:8080`), Debezium Connect (`:8083`, Mongo/ES Sink) | `06-kafka.sh`, `09-debezium.sh`, `10-kafka-sink-plugins.sh` |
| 데이터 레이크 (GW) | `gw-01` | `192.168.0.181` | Hadoop 3.4.3 · Spark 4.1.4 클라이언트 (`hdfs`/`yarn`/`spark-submit`) | `12-hadoop.sh`, `13-spark.sh` |
| 데이터 레이크 (Master) | `master-01` | `192.168.0.182` | HDFS NameNode (`:9000`/`:9870`), YARN RM (`:8032`/`:8088`), Spark History (`:18080`) | `12-hadoop.sh`, `13-spark.sh` |
| 데이터 레이크 (Worker) | `worker-01` / `worker-02` / `worker-03` | `192.168.0.183` / `.184` / `.185` | HDFS DataNode (`:9866`), YARN NM (`:8042`), Spark 외부 셔플 (`:7337`) | `12-hadoop.sh`, `13-spark.sh` |
| 오브젝트 스토리지 | 호스트 `.161` / `.162` | `192.168.0.161` / `.162` | MinIO 2노드 4볼륨 분산 클러스터 (Windows 네이티브, API `:9000` / Console `:9001`) | `08-minio-win.ps1` |
| CI/CD | `jenkins` | `192.168.0.251` | Jenkins 블루-그린 배포 서버 | — |

> 비밀번호·TLS 인증서·SSH 키 등 비밀정보는 저장소에 포함하지 않으며, 부트스트랩 실행 인자·Jenkins Credentials로 주입하거나(TLS 인증서는 부트스트랩 후 서버에 별도 복사) 관리합니다.

---

## 관련 문서

- 블루-그린 무중단 배포 및 라이브 운영 원칙: [docs/02-live-zero-downtime-deploy.md](../docs/02-live-zero-downtime-deploy.md)
- 서비스별 논리 RDB 분리 기준: [docs/01-service-rdb-boundaries.md](../docs/01-service-rdb-boundaries.md)
- 전체 문서 목차: [docs/README.md](../docs/README.md)
