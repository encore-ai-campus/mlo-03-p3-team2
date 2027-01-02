# Spark 코드 단계별 폴더 이동 — PLAN

- 위험도: R3 | 담당: 이세훈 | 상태: [완료](REVIEW.md) (서버 반영은 [061](../061-gw01-watch-rollout/REVIEW.md))

## 1. 목적과 범위
- 목적: `pipeline/spark/`에 모여 있는 코드를 `common`·`bronze`·`silver`·`gold`·`validation`·`script`로 옮겨 단계별로 찾기 쉽게 한다.
- 제외 범위: `gold_batch.py` 분리(2차), 계산식 변경, `gw-01` 서버 반영

## 2. 변경 계약 · 인수 조건 (AC)
- API / DB / 화면 / HDFS 경로 / 체크포인트: 없음
- AC-01: 옮긴 Python 파일은 내용이 바뀌지 않는다.
- AC-02: `submit.sh`의 세 작업이 이동 전과 같은 옵션과 코드로 제출된다.

## 3. 수정 파일 · 검증 · 복구
- 수정 파일: `pipeline/` 아래 이동 파일, `script/submit.sh` 경로, systemd 서비스 2개의 실행 경로, README
- 검증 명령: `python -m ruff check pipeline`, `bash -n pipeline/script/submit.sh`, 제출 인자 이동 전후 비교
- 데이터 호환성: 같은 체크포인트와 HDFS 경로를 쓰므로 데이터 이전이 없다.

## 4. 서버 반영 순서 (작업자 확인 후 별도 실행)
1. 서버 코드와 저장소 코드의 차이를 비교한다.
2. 두 타이머를 멈추고 `/home/hadoop/enshora-timers-01`과 systemd 서비스 2개를 백업한다.
3. 폴더 구조 그대로 배치하고 서비스 파일을 교체한 뒤 `gold-preview`로 확인한다.
4. 타이머를 다시 켜고 다음 정기 Gold 결과를 확인한다. 실행 중인 Bronze 앱은 멈추지 않는다.
- 롤백: 타이머를 멈추고 백업한 폴더와 서비스 파일로 되돌린 뒤 다시 켠다.
