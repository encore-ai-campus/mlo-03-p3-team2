# Debezium VM 설치 역할 검증

- [변경 계획](PLAN.md)

## 검증 결과

- `bash -n infra/vm-bootstrap/roles/09-debezium.sh`, PowerShell `Parser.ParseFile`, `git diff --check`를 통과했다.
- Kafka 4.4.0 배포 파일은 Apache SHA-512 체크섬으로 확인했다.
- `.180`에서 Kafka와 ZooKeeper의 토픽 목록 및 Kafka 소비자 그룹이 비어 있는 것을 확인한 후 `06-kafka.sh`로 새 KRaft 클러스터를 구성했다.
- Kafka 브로커 4.4.0과 KRaft 리더, Connect REST 4.4.0, MariaDB 플러그인 3.8.0.Final을 확인했다.
- `kafka`, `kafbat-ui`, `kafka-connect`는 실행 중이고 `zookeeper`는 중지 및 자동 시작 해제 상태다.
- Kafbat UI HTTP 200, `connect-configs`, `connect-offsets`, `connect-status`, `__consumer_offsets` 생성 및 `.169:3306` TCP 접속을 확인했다.
- 추가 CDC 검증에서 `.169`의 격리된 테스트 테이블에 대한 INSERT·UPDATE·DELETE 이벤트를 `.180`의 `cdc-smoke-7b3f16ef.cdc_smoke_7b3f16ef.events` 토픽에서 각각 `c`, `u`, `d`로 수신했다.
- 테스트 커넥터 삭제 및 임시 MariaDB 스키마·계정 제거를 확인했다. Kafka 테스트 토픽에는 합성 이벤트를 검증 기록으로 보존했다.

## 보완 및 복구

- PR 전 검토에서 DB 역할에 원격 리스너 사전 확인을 추가했다. binlog 파일 이름이 설정되지 않은 신규 DB는 `mariadb-bin`을 사용한다.
- 첫 시도에서 Connect는 기동했으나 플러그인이 발견되지 않아 Kafka 3.9.2와 ZooKeeper로 복구했다. 플러그인 전용 디렉터리의 상위 경로를 `plugin.path`로 지정한 뒤 재배포해 로드를 확인했다.
- 기존 Kafka 설치 파일, 서비스 설정 및 ZooKeeper·Kafka 저장소의 백업은 `.180`의 `/var/backups/enshora-kafka-3.9.2.3nNol5`에 보존했다. 기존 데이터나 서비스 파일을 삭제하지 않았다.
- 복구 시 새 Connect와 Kafka를 중지한 뒤 백업의 설치와 설정을 되돌리고 ZooKeeper, Kafka, Kafbat 순으로 시작한다. 전환 후 발생한 Kafka 데이터는 별도로 보존한다.

## 남은 확인과 공유 사항

- `.169`에서는 기존 DB 설정을 조회하고 별도 테스트 스키마로 CDC를 검증했다. DB 역할의 쓰기 동작과 VM 초기화 전체는 운영 환경에서 실행하지 않았다.
- 배포 직후 `.180` 루트 파일시스템 여유 공간은 755MB였다.
