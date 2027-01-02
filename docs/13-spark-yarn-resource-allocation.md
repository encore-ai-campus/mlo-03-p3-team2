# Spark·YARN 자원 할당 운영 기록

Spark/YARN의 자원 기준값, 변경 근거, 장애 대응을 기록합니다. 아래 기준값은 **2026-12-31 확인 기준**입니다. 변경이 생기면 기준표를 갱신하고, 변경 전 값과 검증 결과는 하단 이력에 남깁니다.

## 1. 기준값과 설정 위치

| 범위 | 기준값 | 설정·근거 |
| --- | --- | --- |
| VM 사양 | `gw-01` 2 vCPU / 2 GB, `worker-01~03` 각 2 vCPU / 4 GB | [인프라 사양](08-infra-hardware.md), [VM 교체 실측](09-vm-cloud-migration.md) |
| YARN 워커 | 워커당 컨테이너에 할당할 수 있는 메모리 3,072 MiB / 2 vcores. 컨테이너 요청 최소 512 MiB, 최대 3,072 MiB | [Hadoop 설정](../infra/vm-bootstrap/12-hadoop.sh) · 실제 설정은 `yarn-site.xml`, 큐 한도는 `capacity-scheduler.xml` |
| Spark 공통 기본값 | 드라이버 힙 512 MiB, executor 힙 512 MiB / 1코어, 동적 할당 시 executor 최대 2개 | [Spark 설정](../infra/vm-bootstrap/13-spark.sh) · 실제 설정은 제출 노드의 `spark-defaults.conf`와 앱별 제출 인수 |
| 정기 Gold | 매시 00분·30분에 실행. 서비스 제한 25분. Silver와 Gold를 YARN cluster 모드로 차례로 제출 | [타이머](../pipeline/script/enshora-gold-production.timer), [서비스](../pipeline/script/enshora-gold-production.service), [제출 스크립트](../pipeline/script/submit.sh) |
| KcELECTRA Gold | **드라이버 컨테이너 요청 2,048 MiB** = JVM 힙 512 MiB + 오버헤드 1,536 MiB. CPU 스레드 1개, 추론 배치 16건 | Gold 모델 모드에서만 적용하는 [PR #354](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/354)의 기준값. `KCELECTRA_DRIVER_OVERHEAD_MIB`, `KCELECTRA_BATCH_SIZE`는 [Gold 환경변수 예시](../pipeline/script/admin.env.example) 참고 |

`gw-01`은 제출을 담당하고, cluster 모드의 Gold 드라이버와 추론 프로세스는 YARN 워커에서 실행됩니다. 드라이버 요청량은 해당 컨테이너의 예약 메모리입니다. executor와 Bronze 컨테이너는 별도로 배정됩니다. Spark JVM 힙, JVM과 자식 프로세스의 최대 표본 RSS, 워커 OS 가용 메모리는 각각 따로 기록합니다.

## 2. 장애 시 확인 순서

1. ResourceManager에서 Silver·Gold 앱 ID, 상태, 큐, 배정된 워커, 컨테이너 진단 메시지를 확인합니다. 앱별 제출·실행 시작·종료 시각을 남깁니다. Bronze raw·chat 상태와 다음 Gold 예약 시각도 함께 확인합니다.
2. `ACCEPTED`에서 계속 대기하면 큐의 ApplicationMaster 한도와 워커별 남은 메모리·vcore를 확인합니다. 클러스터의 자원 합계만으로는 컨테이너가 한 워커에 배정될 수 있는지 판단하기 어렵습니다.
3. 메모리 오류는 드라이버·executor 중 어느 컨테이너에서 발생했는지 먼저 확인합니다. JVM 힙 OOM이면 해당 JVM 힙과 입력 규모를, 물리 메모리 한도 초과면 컨테이너 요청량과 JVM·자식 프로세스의 최대 표본 RSS를 대조합니다. 모델 추론 메모리가 커졌다면 배치 크기를 낮춰 비교합니다.
4. 모델 요청 시간 초과는 첫 요청 120초, 이후 묶음당 60초인 추론 제한과 Gold 서비스의 25분 제한을 구분해 확인합니다. [방송별 처리 검증](changes/047-chat-kcelectra-gold/REVIEW.md)에 따라 해당 방송의 `no_sentiment` 적재와 다른 지표 갱신 여부를 확인합니다.

`APP_ID`에 위에서 확인한 Silver 또는 Gold 앱 ID를 넣어 조회합니다.

```bash
systemctl list-timers enshora-bronze.timer enshora-gold-production.timer
yarn node -list -all
yarn application -list -appStates SUBMITTED,ACCEPTED,RUNNING
yarn application -status "$APP_ID"
yarn logs -applicationId "$APP_ID"
```

## 3. 설정 변경과 검증

1. 변경할 앱과 설정을 하나씩 정합니다. Gold 모델 문제라면 Gold 제출 설정부터 비교합니다. Spark 전역 기본값이나 YARN 워커 한도를 바꿀 경우 Bronze 등 같은 클러스터의 앱에도 미치는 영향을 확인합니다.
2. 같은 입력으로 변경 전후를 격리 미리보기에서 비교합니다. 입력 채팅·방송 수, Silver → Gold 전체 시간, YARN 배정 대기, 드라이버·모델 최대 표본 RSS, 워커 CPU·최소 가용 메모리, Bronze 앱 상태를 기록합니다. 운영 DB는 연결하지 않고 결과는 HDFS 격리 경로에 씁니다.
3. 집계 일치와 다음 정기 Gold 전 완료 여부를 확인합니다. 운영 반영 후에는 첫 예약 실행의 HDFS 공개본, `_DB_COMMITTED`, Bronze 상태를 확인하고 실제 적용값을 기록합니다. 실패 시 되돌릴 설정값과 확인 방법을 변경 전에 남깁니다.

## 4. 변경·장애 이력

| 날짜(KST)·담당 | 앱·환경 | 변경 전 → 변경 후 또는 장애 증상 | 검증 결과·근거 | 적용 상태·되돌릴 값 |
| --- | --- | --- | --- | --- |
| 2026-12-31 · 채팅 파이프라인 | Gold / 격리 YARN | 드라이버 요청량 1,536 → 2,048 MiB 비교 | 5방송 1,184건. 전체 258.93 → 256.25초, 드라이버 최대 표본 RSS 1,589.9 → 1,564.0 MiB. 두 설정의 집계 일치. [상세 측정](evidence/benchmark/2026-12-31-chat-kcelectra-load.md) | 2,048 MiB를 PR 기본값으로 채택. 운영 적용 여부는 별도 반영 기록에서 확인. |
| 2027-01-01 · 검색 파이프라인 | 방송 Gold·검색 Bronze / 운영 YARN | 검색 Bronze가 상시 실행되면서 수집 작업 3개가 AM 메모리 3,072 MiB를 점유했다. 방송 Gold 요청 2,048 MiB를 더한 5,120 MiB가 한도 4,608 MiB를 넘어 20:30 정기 집계가 `ACCEPTED`에서 대기했다. [#347 장애 기록](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/347#issuecomment-8280516699) | 운영 확인 기록상 22:31 정기 회차에서 방송 Gold 성공(22:34:14) → 검색 Bronze 시작(22:34:21) → 검색 Gold 시작(22:34:39) → 전체 완료(22:35:03). 두 검색 YARN 앱 모두 `SUCCEEDED`, User DB 인기 검색어 1~8위 유지. | 운영 적용. 검색 Bronze를 30분 배치로 전환해 방송 Gold 성공 뒤 검색 Bronze와 Gold를 순서대로 실행한다. YARN 한도와 방송·채팅 작업 설정은 유지한다. [PR #409](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/409) · [전환·복구 계획](changes/089-popular-keyword-batch/PLAN.md) |

새 변경이나 장애가 발생하면 표에 행을 추가합니다. 장애는 원인, 임시 조치, 복구 후 검증을 남깁니다. 측정 상세와 앱 ID는 `docs/evidence/`에 저장하고, 구현·운영 절차와 롤백은 해당 `docs/changes/`의 `PLAN.md`·`REVIEW.md`를 연결합니다.
