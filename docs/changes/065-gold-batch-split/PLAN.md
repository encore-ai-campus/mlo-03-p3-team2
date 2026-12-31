# `gold_batch.py` 분리와 `spark/` 폴더 정리 — PLAN

- 위험도: R3 | 담당: 이자연(이동) · 전희정(채팅·감성 확인) | 상태: 승인 · 구현·로컬 검증 완료 · 서버 반영 전
- [이슈 #347](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/347) · 이전 작업 [055 폴더 이동](../055-spark-folder-move/PLAN.md) · [061 서버 반영](../061-gw01-watch-rollout/REVIEW.md)

## 1. 목적과 범위
- 목적: `pipeline/spark/gold_batch.py`(1,024줄)에 섞인 채팅 Silver와 HDFS 공통 함수를 나눠, 모든 Spark 코드를 단계별 폴더에서 찾게 한다.
- 제외 범위: 계산식·실행 순서 변경, KcELECTRA 운영 반영(047), 서버의 `knu_lexicon.py` 수정본 정리

## 2. 변경 계약 · 인수 조건 (AC)
- API / DB / 화면 / HDFS 경로 / 체크포인트 / 환경변수: 없음

| 새 파일 | 옮길 내용 |
| --- | --- |
| `common/hdfs.py` | `hdfs_exists`, `read_parquet_or_empty`, `chat_partition_backup`, `replace_chat_partition` |
| `silver/chat_silver.py` | `CHAT_ROOT`, `CHAT_SCHEMA`, `timestamp_value`, `latest_entity_events`, `chat_snapshot`, `materialize_chat` 앞부분(새 함수 `materialize_chat_silver`) |
| `gold/gold_batch.py` | 나머지. `materialize_chat`은 Silver 함수를 호출한 뒤 감성·일별 집계를 이어서 한다. |

- `chat_partition_backup`은 감성 값을 보존하는 Gold 코드도 쓰므로 공통에 둔다. `SILVER_ROOT`는 두 파일이 같은 환경변수로 각각 읽는다.
- import 방향은 `gold → silver → common`이다. `materialize_chat_silver`는 Bronze가 비면 `None`, 아니면 Silver 저장·교체·품질 집계까지 마친 DataFrame을 돌려준다. Gold는 `None`을 받으면 지금처럼 `(None, False)`를 반환한다.
- AC-01: 옮긴 함수의 본문이 이동 전과 같다. `materialize_chat`만 둘로 나누고 처리 순서는 유지한다.
- AC-02: `submit.sh gold-batch`의 옵션은 그대로이고 앱 경로와 묶음 파일만 바뀐다. Bronze 제출의 묶음 내용은 바뀌지 않는다.
- AC-03: 같은 Bronze 입력과 감성 설정으로 실행한 `gold-preview` 결과가 이동 전후 모든 행·지표에서 같다(실행 시각 제외).
- AC-04: `pipeline/spark/`가 없고, 실행 안내는 `script/README.md` 한 곳에 있다.

## 3. 수정 파일 · 검증 · 복구
- 코드: 새 파일 3개, `script/submit.sh`(앱 경로, `gold-batch` 분기의 묶음 최상위에 `hdfs.py`·`chat_silver.py` 추가). 같은 묶음을 받는 `silver_compact.py`는 두 파일을 쓰지 않는다.
- 테스트: `test_chat_medallion.py`의 `patch.multiple`에서 `CHAT_ROOT`는 `chat_silver`, `SILVER_ROOT`는 두 모듈, `CHAT_GOLD_ROOT`는 `gold_batch`에 적용한다. `write_bronze`의 `CHAT_SCHEMA`·`CHAT_ROOT`도 `chat_silver`로 바꾼다. 다른 테스트와 `check_gold.py`는 `gold_batch`를 그대로 import한다.
- 문서: `spark/README.md`를 `script/README.md`에 합치고 `PYTHONPATH`에서 `spark`를 뺀다. "서버에는 이전 배치가 남아 있다"는 안내는 061 결과로 고친다. `pipeline/README.md`와 `SPEC.md`를 갱신하고, 지난 작업 문서는 깨지는 링크만 고친다.
- 로컬 검증: `python -m ruff check pipeline`, `python -m ruff format --check pipeline`, `bash -n pipeline/script/submit.sh`, 함수 본문 비교, 가짜 `spark-submit`으로 제출 인자·묶음 비교
- `gw-01` 검증: 분리된 시험 폴더에서 `validation/` 검사와 `gold-preview`를 실행한다. 로컬에는 Java가 없다. `legacy` 미리보기는 모델을 실행하지 않으므로, 새 묶음에서 KcELECTRA가 실행되는지는 희정 님과 격리 경로에서 따로 확인한다.
- 데이터 호환성: 스키마와 저장 경로가 같아 데이터 이전이 없다. 미적재 공개본도 그대로 읽는다.

## 4. 작업 순서 · 서버 반영 (별도 승인)
1. **순서 합의**: 희정 님과 KcELECTRA 운영 반영 중 무엇을 먼저 할지 정한다. 이 작업을 먼저 하는 안을 제안한다. 모델 반영을 옛 경로에서 한 번, 새 경로에서 또 한 번 확인하지 않아도 되기 때문이다.
2. 코드 이동·로컬 검증·PR 병합. Spark 코드는 병합해도 서버에 자동 배포되지 않는다.
3. 방송이 없고 정기 배치(매시 0분·30분)가 끝난 직후 Gold 타이머만 멈춘다. Gold 서비스와 YARN 작업이 끝났는지 확인하고, 이동 전 코드로 비교용 `gold-preview`를 실행한 뒤 서버 파일을 백업한다.
4. 새 파일과 `submit.sh`를 함께 배치한다. `gold/knu_lexicon.py`와 `admin.env`는 덮어쓰지 않는다. `gold/kc_electra.py`는 같은 커밋의 버전으로 맞춘다. 감성 모드는 반영 당시의 서버 설정을 유지한다(047을 먼저 반영했다면 `kcelectra`).
5. 새 경로의 `script/run_cycle.sh gold-preview`로 AC-03을 확인하고 타이머를 켠 뒤, 새 실행 ID의 `_DB_COMMITTED`와 관리자 화면 값을 확인한다. Bronze 앱은 재시작하지 않는다. 미리보기는 운영과 잠금을 함께 쓰므로 다음 0분·30분 전에 끝낸다. 그 시각을 넘기면 타이머를 켜는 즉시 배치가 실행된다.
- 중단 기준: 미리보기 값이 하나라도 다르면 타이머를 켜지 않는다.
- 롤백: Gold 타이머를 멈추고 백업한 `submit.sh`와 `spark/gold_batch.py`로 되돌린다. 다시 켜기 전에 `_DB_COMMITTED`가 없는 공개본이 있는지와 재적재 순서를 확인한다. 서버의 `spark/`는 정기 배치가 정상인 것을 확인할 때까지 지우지 않는다.
