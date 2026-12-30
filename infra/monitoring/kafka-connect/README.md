# Kafka Connect 상태 알림

서버 부팅 2분 뒤부터 5분마다 Connect를 읽어 커넥터 또는 task 실패와 복구를 디스코드에 알립니다. Connect 조회가 연속 2회 실패하면 별도로 한 번 알립니다. 상태는 systemd가 관리하는 `/var/lib/enshora-connect-alert/state.json`에 기록합니다.

## 설치

`kafka-01`에서 Python 3.9 이상과 디스코드 접속이 가능한지 확인합니다. 인프라 담당자와 설치 일정을 공유한 뒤 이 폴더에서 실행합니다.

```sh
sudo install -d -m 0755 -o root -g root /opt/enshora-connect-alert
sudo install -m 0755 -o root -g root connect_alert.py /opt/enshora-connect-alert/
sudo install -m 0644 -o root -g root enshora-connect-alert.service enshora-connect-alert.timer /etc/systemd/system/
sudo install -m 0600 -o root -g root /dev/null /etc/enshora-connect-alert.env
sudoedit /etc/enshora-connect-alert.env
```

환경 파일 생성은 최초 설치 때만 실행합니다. 편집기에서 `DISCORD_WEBHOOK_URL`에 실제 주소를 입력합니다. 필요하면 `CONNECT_URL`도 설정합니다. 비밀값은 명령줄과 저장소에 남기지 않습니다.

## 확인

```sh
sudo systemd-analyze verify /etc/systemd/system/enshora-connect-alert.service /etc/systemd/system/enshora-connect-alert.timer
sudo systemctl daemon-reload
/usr/bin/python3 /opt/enshora-connect-alert/connect_alert.py --dry-run
sudo systemctl enable --now enshora-connect-alert.timer
systemctl list-timers enshora-connect-alert.timer
sudo journalctl -u enshora-connect-alert.service -n 30
```

dry-run은 기본 Connect 주소와 현재 폴더의 상태를 사용합니다. 운영 확인 시 저널에서 두 번 이상 실행됐는지 확인합니다. 시험 알림만 보내려면 아래 명령을 실행합니다.

```sh
sudo systemd-run --wait --collect --property=EnvironmentFile=/etc/enshora-connect-alert.env /usr/bin/python3 /opt/enshora-connect-alert/connect_alert.py --test
```

## 제거

```sh
sudo systemctl disable --now enshora-connect-alert.timer
sudo systemctl stop enshora-connect-alert.service
sudo rm /etc/systemd/system/enshora-connect-alert.service /etc/systemd/system/enshora-connect-alert.timer /opt/enshora-connect-alert/connect_alert.py /etc/enshora-connect-alert.env
sudo systemctl daemon-reload
```

Kafka와 Connect 및 DB 설정은 변경 없이 동작합니다. 서버가 꺼지거나 디스코드 접속이 끊긴 동안에는 알림을 받을 수 없습니다.
