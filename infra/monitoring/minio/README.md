# MinIO 저장소 장애 알림 (`infra/monitoring/minio/`)

`kafka-01`(`.180`, 물리 호스트 `.163`)에서 1분마다 MinIO 2노드(`.161`·`.162`)의 생존 여부와 쓰기·읽기 쿼럼을 점검해, 상태가 바뀔 때만 디스코드 웹훅으로 알립니다.

## 감시 항목 및 알림 규칙

- **노드 생존**: 각 노드의 `GET /minio/health/live` (2회 연속 실패 시 알림, 정상 복구 시 1회 복구 알림)
- **쓰기 쿼럼**: 모든 노드에서 `GET /minio/health/cluster`가 `200`이 아닌 상태가 2회 연속 발생 시 알림, 복구 시 1회 알림
- **읽기 쿼럼**: 모든 노드에서 `GET /minio/health/cluster/read`가 `200`이 아닌 상태가 2회 연속 발생 시 알림, 복구 시 1회 알림
- 디스코드 전송이 성공한 뒤에만 상태 파일(`/var/lib/enshora-minio-alert/state.json`)을 저장해, 일시적 전송 실패 시 다음 주기에 재전송합니다.

## 설치 방법 (`kafka-01`)

```bash
sudo mkdir -p /opt/enshora-minio-alert
sudo cp minio_alert.py /opt/enshora-minio-alert/minio_alert.py
sudo chmod 755 /opt/enshora-minio-alert/minio_alert.py

sudo cp enshora-minio-alert.service /etc/systemd/system/
sudo cp enshora-minio-alert.timer /etc/systemd/system/
```

환경 파일(`/etc/enshora-minio-alert.env`)은 `root` 소유 `600` 권한으로 직접 작성합니다(저장소 커밋 금지, 실제 입력 시 `.161`·`.162` 앞에 [SPEC.md](../../../SPEC.md) 기준 사설 대역 앞 세 옥텟을 붙여 기입):

```bash
sudo tee /etc/enshora-minio-alert.env >/dev/null <<'EOF'
DISCORD_WEBHOOK_URL=<디스코드 웹훅 주소>
MINIO_NODES=http://.161:9000,http://.162:9000
EOF
sudo chmod 600 /etc/enshora-minio-alert.env
```

## 검증 및 활성화

```bash
sudo systemd-analyze verify /etc/systemd/system/enshora-minio-alert.service /etc/systemd/system/enshora-minio-alert.timer
sudo bash -c 'set -a; source /etc/enshora-minio-alert.env; /usr/bin/python3 /opt/enshora-minio-alert/minio_alert.py --dry-run'
sudo bash -c 'set -a; source /etc/enshora-minio-alert.env; /usr/bin/python3 /opt/enshora-minio-alert/minio_alert.py --test'

sudo systemctl daemon-reload
sudo systemctl enable --now enshora-minio-alert.timer
systemctl status enshora-minio-alert.timer --no-pager
journalctl -u enshora-minio-alert.service -n 20 --no-pager
```

## 제거 (롤백)

```bash
sudo systemctl disable --now enshora-minio-alert.timer
sudo rm -f /etc/systemd/system/enshora-minio-alert.service /etc/systemd/system/enshora-minio-alert.timer /etc/enshora-minio-alert.env
sudo rm -rf /opt/enshora-minio-alert /var/lib/enshora-minio-alert
sudo systemctl daemon-reload
```
