# Debezium VM 설치 역할 추가

- 위험도 R3 · 담당 영역 인프라 · 상태 구현 및 배포 검증 완료
- 기준 브랜치 `main` (`749183c`), PR 브랜치 `feat/debezium-cdc-bootstrap`

## 목적과 범위

- `infra/vm-bootstrap/roles/09-debezium.sh`를 추가해 두 VM의 수동 설치 절차를 재현한다.
- 설치 기준은 `06-kafka.sh`의 Kafka 4.4.0 KRaft와 공식 검증 조합인 Debezium 3.8.0.Final이다.
- 전환 전 `192.168.0.180`은 Kafka 3.9.2 ZooKeeper 모드였다. 토픽·오프셋·클러스터 설정을 사전 확인하고 설치 경로·서비스·데이터를 백업한다.
- 빈 클러스터인 경우 새 KRaft 저장소로 전환한다. 기존 데이터가 있으면 ZooKeeper에서 KRaft로의 마이그레이션이 선행되어야 한다.
- 운영 DB 스키마 변경, 운영 DB 재시작, 새 커넥터 인스턴스 등록은 배포 범위에서 제외한다.

## 변경 계약과 인수 조건

- DB `192.168.0.169`에서 `09-debezium.sh db`로 기존 원격 리스너를 확인하고 `server-id`, binlog, `ROW`, `FULL`, 비압축 로그를 구성한다.
- 별도 MariaDB 설정 파일을 사용하고 설정이 필요한 경우에만 재시작한다. 기존 binlog 파일 이름과 복제 서버 ID는 보존한다.
- 신규 Debezium 계정은 Kafka 서버 주소에서만 접속하도록 하고 공식 문서의 권한을 적용한다. 비밀번호는 실행 시 입력하며 기존 계정의 비밀번호는 유지한다.
- Kafka `192.168.0.180`에서 `09-debezium.sh connect`로 `06`이 제공하는 Kafka 4.4.0 설치를 사용한다. MariaDB 클라이언트, Debezium MariaDB 플러그인 `3.8.0.Final`, 전용 Connect 설정을 추가한다.
- 기존 워커 그룹과 내부 토픽 이름, JSON 변환기, 복제 계수 1을 유지한다. Connect REST는 로컬에 바인딩한다.
- 기존 역할 스크립트의 systemd 방식을 따라 Connect 워커만 관리한다. 수동으로 실행 중인 워커가 있으면 중복 실행을 막고 전환 절차를 안내한다.
- `bootstrap-vm.ps1`의 `-Role debezium`으로 새 Kafka VM에 Connect 역할을 추가할 수 있게 하고 기존 VM은 역할 스크립트를 직접 실행하도록 문서화한다.

## 검증과 복구

- 새 셸 파일은 `bash -n`, PowerShell은 파서로 문법만 검증한다.
- SSH 읽기 전용 검증으로 DB 설정과 비밀번호를 제외한 계정 권한, Kafka 버전, Connect REST와 플러그인 상태를 대조한다.
- DB SSH 확인 결과 MariaDB 10.11.14, binlog 활성, `ROW/FULL`, `server_id=1`, 비압축, 기존 `debezium`@`%`에 5개 권한이 설정되어 있다.
- 전환 전 Kafka 서버에 Java 17, MariaDB 클라이언트, 플러그인 3.7.1.Final과 워커 설정이 있었다. Connect 프로세스·서비스·8083 리스너는 없었다.
- `/etc/profile.d/kafka.sh`가 없는 현장 상태를 반영해 Java와 힙은 Connect 서비스에 직접 지정한다.
- 승인된 `.180` 배포의 완료 기준은 Kafka 4.4.0·KRaft, Kafka Connect REST 4.4.0, MariaDB 플러그인 3.8.0.Final 확인이다.
- DB 롤백 시 추가한 설정만 제거하거나 복구하고 재시작한다. 새 계정의 권한 철회 여부는 사용 중인 작업을 확인한 뒤 판단하며 binlog 파일은 보존한다.
- Kafka 롤백 시 새 서비스를 중지하고 기존 설정·설치 경로·저장소와 ZooKeeper 서비스를 복구한다. 기존 데이터는 보존한다.
- 완료 시 `REVIEW.md`와 `PLAN.md` 작업 인덱스에 검증 결과를 남기고 DB·Kafka 영향과 호환성 확인 결과를 팀에 공유할 수 있게 정리한다.
