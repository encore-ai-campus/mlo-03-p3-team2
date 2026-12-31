# gw-01 Spark 타이머

Bronze는 2분마다 YARN 앱 상태를 확인하고 실행 중이 아니면 재제출합니다.
Gold는 매시 0분·30분에 실행됩니다. `gold-production`은 운영 DB에 저장하고 `gold-preview`는 DB에 저장하지 않습니다.
종료 유예는 기본 15분이며 채팅 재처리 기간은 기본 2일입니다.

| 파일 | 역할 |
| --- | --- |
| `run_cycle.sh` | 실행 모드를 선택하고 같은 폴더의 `submit.sh` 호출 |
| `submit.sh` | 단계별 폴더의 코드를 묶어 YARN에 제출 |
| `.env.example` | 직접 제출할 때 쓰는 환경 설정 예시 |
| `enshora-bronze.service` | hadoop 계정으로 Bronze 상태 확인 및 재제출 |
| `enshora-bronze.timer` | Bronze 실행 예약 |
| `enshora-gold-production.service` | hadoop 계정으로 운영 Gold 실행 |
| `enshora-gold-production.timer` | 운영 Gold 실행 예약 |
| `admin.env.example` | 운영 Gold DB 접속 설정 예시 |

저장소의 `pipeline/` 아래 `common/`, `bronze/`, `silver/`, `gold/`, `spark/`, `script/`를 폴더 구조 그대로 서버의 `/home/hadoop/enshora-timers-01/` 아래에 둡니다. `submit.sh`가 옆 폴더의 코드를 찾으므로 파일을 한 폴더에 모으면 제출이 실패합니다. 유닛 4개는 `/etc/systemd/system/`에 둡니다.
서버의 `submit.sh`, `gold_batch.py`, `knu_lexicon.py`에는 채팅 삭제 명령, 줄바꿈, 보류 중인 감성사전 형식 지원 관련 차이가 있어 옮기지 않았습니다.
`enshora-gold-preview` 유닛은 서버에 남아 있으나 예약 대상에서 제외되어 있으며 저장소에는 포함하지 않았습니다.

> 서버에는 아직 이전 배치(모든 파일을 한 폴더에 둔 상태)가 남아 있습니다. 새 `submit.sh`나 유닛만 따로 복사하지 말고 [055 계획](../../docs/changes/055-spark-folder-move/PLAN.md)의 순서대로 함께 교체합니다.

## 설치·확인·중지

1. 기존 서버 파일을 먼저 백업하고 저장소 파일과 비교한 뒤 교체합니다.
2. 예시를 참고해 `/etc/enshora-gold/admin.env`를 만들고 root 소유, 권한 `600`으로 설정합니다. DB 암호는 Hadoop CredentialProvider에 둡니다.
3. gw-01에서 유닛을 다시 읽고 두 타이머를 활성화한 뒤 일정과 로그를 확인합니다.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now enshora-bronze.timer enshora-gold-production.timer
systemctl list-timers enshora-bronze.timer enshora-gold-production.timer
sudo journalctl -u enshora-bronze.service -u enshora-gold-production.service -n 50
```

예약 실행을 중지하려면 두 타이머를 비활성화합니다. YARN에서 이미 실행 중인 Bronze 앱은 계속 실행됩니다.

```bash
sudo systemctl disable --now enshora-bronze.timer enshora-gold-production.timer
```
