# 종료 방송 Gold에 KcELECTRA 적용 — 검증 기록

- [구현 계획](PLAN.md) · [이슈 #305](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/305) · 초기 검증 기준 `main@8ed5257` · 최종 기준 `main@fefad9f`

## 구현 및 로컬 확인

- Gold에 명시적으로 `kcelectra` 모드를 지정할 때만 모델 아카이브를 전달한다. 기존 `legacy` 모드와 공개 Gold의 DB 재적재에는 모델 아카이브가 필요 없다.
- [고정 리비전 모델 메타데이터](https://huggingface.co/api/models/aetin/kcELECTRA-interview-sentiment-3class/revision/30cc7a0eea98b65690e7e03a8d09b97fe46cc640)에 MIT가 표시된다. 다운로드한 safetensors의 SHA-256 `ea00015564ee6e53c80eafc077ed548d4a8142e5b861e284917d7823bcae4de6`을 대조했다.
- Spark 4.1.4 로컬 회귀 테스트 2개 통과. 테스트용 Windows 로컬 파일시스템 어댑터를 사용해 Parquet 공개·재적재, 미리보기 JDBC 미호출, 채팅 수정·삭제·KST 날짜 경계 및 추론 실패 직전 Gold 보존을 확인했다.
- 변경 Python의 Ruff와 컴파일, `submit.sh`의 `bash -n`, `git diff --check`를 통과했다. 모의 Spark 제출에서 기존 모드, 모델 모드, 아카이브 누락, 잘못된 배치 크기, 공개본 재적재의 5개 실행 경로를 확인했다.
- 고정 모델과 CPU 런타임을 사용해 로컬 Spark에서 합성 채팅 505건을 모두 분류했다. 두 경로의 채팅 집계는 모두 505건이었고, 모델 결과의 긍정·중립·부정 합계와 분류 건수가 일치했다.
- 보조 모듈을 ZIP으로 전달한 재실행에서 KcELECTRA의 Gold 채팅 집계 구간은 14.24초였다. 모델 로딩 4.51초, 추론 6.32초, 추론 프로세스 최대 표본 RSS 601.6 MiB, 로컬 Spark 관련 프로세스 합산 최대 표본 RSS 1,218.8 MiB를 기록했다. Silver, HDFS, YARN은 이 측정 범위에서 제외했다.

## 격리 YARN 검증

- 저장된 SSH 호스트 키로 gw-01 접속에 성공했고, VM 내 ED25519 공개키의 지문을 대조했다.
- 4411은 실제 Bronze 505건을 분류했고, 기존 모델의 메시지별 분류 505건 및 운영 HDFS의 채팅·주문·좋아요와 일치했다.
- 4412의 현행 CDC에는 방송·세션·채팅 삭제가 반영돼 있다. 격리 복제본에서 삭제 전 이력을 재현해 실제 채팅 8건을 모두 분류했다. 채팅 건수는 기존 운영 채팅 Gold, 주문·좋아요는 동일 CDC의 격리 대조본과 일치했다.
- [YARN 측정 기록](../../evidence/benchmark/2026-12-31-chat-kcelectra-yarn-preview.md)에 두 방송의 배치 시간, 모델과 드라이버 메모리, 워커 부하를 남겼다. 결과 Parquet은 `/test/`에 저장했고 운영 DB 접속은 없었다.
- 이 격리 YARN 실행에는 모델 응답 타임아웃과 MariaDB JDBC 검증을 포함하지 않았다.

## 최신 main 포팅

- `pipeline/gold/kc_electra.py`를 Gold의 보조 모듈로 두고 `pipeline/script/submit.sh`에서 Gold 제출에만 포함한다. 기존 시청·상품 조회 집계와 적재 계약을 유지한다.
- Gold 모델 모드의 JVM 외 메모리를 `KCELECTRA_DRIVER_OVERHEAD_MIB`로 지정할 수 있다. 기본값은 1024 MiB이며 검증의 두 번째 실행에만 1536 MiB를 지정했다.
- Spark 로컬 회귀 테스트 2개, Ruff 검사·포맷, Python 컴파일, 셸 문법 및 diff 검사를 통과했다.

- [다중 방송 부하 검증](../../evidence/benchmark/2026-12-31-chat-kcelectra-load.md)에서 운영과 같은 YARN 자원 설정으로 종료 방송 채팅 1,184건을 처리했다. 1,536 MiB와 2,048 MiB 두 배치가 성공했고, 분류 및 기존 집계가 일치했다. 기존 Bronze 앱은 실행 중이었고 운영 타이머는 시작 전에 이미 비활성이었다.

## 방송별 타임아웃 · 로컬 검증

- `main@c2d537f` 기준으로 30분 Gold 작업에 KcELECTRA를 유지했다. KcELECTRA 제출의 드라이버 요청 기본값은 2,048 MiB(힙 512 MiB + 오버헤드 1,536 MiB)다.
- 무응답을 재현해 모델 프로세스가 종료되고 다음 요청에서 새 프로세스로 분류되는 것을 확인했다. 실제 고정 모델도 로컬에서 두 요청에 걸쳐 합성 채팅 3건을 분류했다.
- 로컬 Spark Parquet에서 일부 요청 후 타임아웃이 난 방송의 이전 감성 건수와 모델 정보를 보존하면서 새 채팅 건수를 반영했다.
- 로컬 MariaDB 10.11에 실제 JDBC로 적재했다. 기존 감성 값이 있는 타임아웃 방송은 감성 값과 모델 실행 시각이 그대로였고, 채팅·매출·주문·좋아요·시청 값은 갱신됐다. 첫 분석에서 시간 초과된 방송의 감성 값은 NULL이었고 정상 방송의 모델 결과도 저장됐다.
- 로컬 회귀 테스트 3개를 통과했다. 한 회차에 시간 초과 방송과 정상 방송이 있을 때 통합 Gold가 각각 `no_sentiment`와 `full`로 전달되는 것을 확인했다. Ruff, Python 컴파일, 셸 문법과 diff 검사도 통과했다.
- gw-01, 운영 HDFS, 운영 DB에는 접속하지 않았다. 운영 YARN에서 변경된 타임아웃 경로의 검증과 배포는 별도로 남는다.
