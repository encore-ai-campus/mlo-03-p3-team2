# Kafka 커넥터 멈춤 알림 — PLAN

- 위험도 R3 · 담당 이자연 · 상태 운영 설치 완료 ([REVIEW](REVIEW.md)) · 공유 조경호(`kafka-01`)

## 1. 목적과 범위

- 상품 검색 커넥터가 2026-12-30 09:42 이후 멈췄지만 알림이 없어 수동 점검으로 발견했다([PR #267](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/267)). 멈추면 약 5분 안에 디스코드로 알린다.
- 제외: 커넥터 자동 재시작, DLQ, 밀린 메시지 수 알림, 공용 Prometheus 변경. DLQ는 검색 화면이 이 색인을 읽게 될 때 다시 검토한다.

## 2. 동작 계약

- `kafka-01`의 systemd 타이머가 5분마다 `GET http://127.0.0.1:8083/connectors?expand=status`를 조회한다. 읽기만 하고 커넥터는 바꾸지 않는다.
- 커넥터나 task가 하나라도 `FAILED`면 실패로 본다. `STOPPED`·`PAUSED`는 의도한 정지로 보고 제외한다.
- 상태가 **바뀔 때만** 보낸다: 정상→실패, 실패→`RUNNING`(복구). 첫 실행에서 이미 실패한 커넥터도 알린다. 실패 뒤 정지·삭제된 커넥터는 복구로 알리지 않고 기록만 지운다.
- 조회가 2회 연속 실패하면 "Connect 응답 없음"을 한 번, 다시 응답하면 복구를 한 번 보낸다. 응답이 없는 동안 커넥터 상태는 바꾸지 않는다.
- 알림에는 커넥터 이름, task 번호, 상태, 확인 시각(KST)만 담는다. 오류 원문은 데이터가 섞일 수 있어 보내지 않는다.
- 디스코드 전송에 성공한 뒤 상태를 저장한다. 전송에 실패하면 다음 실행에서 다시 보낸다.

## 3. 파일 (`infra/monitoring/kafka-connect/`)

- `connect_alert.py`: Python 표준 라이브러리만 사용. `--dry-run`은 전송과 상태 저장 없이 결과만 출력한다.
- `enshora-connect-alert.service`·`.timer`: root가 아닌 전용 권한(`DynamicUser`)으로 실행하고 상태는 `/var/lib/enshora-connect-alert/`에 저장한다.
- `connect-alert.env.example`: `DISCORD_WEBHOOK_URL` 키와 설명. 실제 값은 작업자가 서버의 `/etc/enshora-connect-alert.env`(root 소유, `600`)에 직접 넣고 로그에 남기지 않는다.
- `test_connect_alert.py`, `README.md`(설치·확인·제거 방법)

## 4. 설치와 복구

1. `kafka-01`에서 Python 3 버전과 디스코드 외부 접속 가능 여부를 확인한다. 불가능하면 설치를 멈추고 실행 위치를 다시 정한다.
2. 작업자가 웹훅을 등록하고, `--dry-run`으로 현재 상태를 확인한 뒤 타이머를 켠다.
- 호환성: DB·토픽·커넥터 설정 변경이 없다. Kafka와 Connect를 재시작하지 않는다.
- 롤백: `systemctl disable --now enshora-connect-alert.timer` 후 설치한 파일을 제거한다. 데이터 복구는 필요 없다.
- 한계: `kafka-01`이 꺼지거나 외부 접속이 끊기면 알림도 오지 않는다.

## 5. 인수 조건과 검증

- AC-01. 가짜 응답으로 task를 `FAILED`로 바꾸면 알림이 1건 오고, 다음 실행에서 반복되지 않으며, `RUNNING`이 되면 복구 알림이 1건 온다.
- AC-02. `STOPPED` 커넥터는 알리지 않는다. 조회 실패는 2회째에 한 번만 알리고, 전송 실패 시 다음 실행에서 다시 보낸다.
- AC-03. 운영에서 타이머가 2회 이상 정상 실행되고, 별도 상태 폴더와 가짜 응답으로 보낸 시험 알림이 디스코드에 도착한다. 운영 커넥터는 멈추지 않는다.
- 단위 테스트, Ruff, `systemd-analyze verify`를 실행하고 결과는 `REVIEW.md`에 남긴다.
