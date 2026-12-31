# 패시브 IDS 보안 메달리온 파이프라인(Bronze · Silver · Gold) — PLAN

- 위험도 R3 · 담당 조경호 · 상태 구현·`gw-01` YARN E2E 검증 완료 ([REVIEW](REVIEW.md)) · 공유 이세훈(`pipeline/` 폴더 규칙·YARN 공용 자원), 이자연(Admin DB 적재·타이머 후속 협의)

## 1. 목적과 범위

- `haproxy-01` 패시브 IDS가 `kafka-01`의 `enshora.security.network.v1`에 적재하는 `alert`·`conn` JSON을 Spark 4.1.4(YARN)로 **Bronze → Silver → Gold** 단계별 Parquet 파이프라인으로 구축한다.
- 대상 파일: `pipeline/common/topics.py`, `pipeline/bronze/security_bronze.py`, `pipeline/silver/security_silver.py`, `pipeline/gold/security_gold.py`, `pipeline/script/submit_security.sh`, `pipeline/validation/tests/test_security_medallion.py`.
- 제외: 기존 `bronze-raw`/`bronze-chat`/`gold-batch` 및 `submit.sh` 수정, Admin DB 테이블 변경, ONNX 추론기(`ai_ready/`는 후속 단계).

## 2. 동작 계약 (Enshora 전용 설계)

- **자원 보호**: YARN 전체(`9,216 MB`, 피크 시 `7,168 MB` 사용)에서 주 서비스 파이프라인을 밀어내지 않도록 `security_bronze.py`는 Structured Streaming + **`trigger(availableNow=True)`** 증분 마이크로배치를 기본으로 실행 후 컨테이너를 즉시 반납한다(필요 시 `--trigger-mode continuous` 선택 가능).
- **1단계 Bronze (`bronze/security_bronze.py`)**: Kafka `enshora.security.network.v1`을 체크포인트(`/checkpoints/enshora/security-bronze-v1`) 기반으로 읽어 `topic`, `kafka_partition`, `kafka_offset`, `kafka_timestamp`, `sensor`, `log_type`, `value`(원문 JSON), `ingested_at`, `ingest_date`(KST)를 `/bronze/enshora/security`에 `ingest_date`, `log_type` 파티션 Parquet으로 추가한다.
- **2단계 Silver (`silver/security_silver.py`)**: 멀티캐스트/링크로컬 노이즈(`fe80::*`, `224.*`, `ff02::*`, 포트 `5353`/`5355`)를 제외하고 `alert`·`conn` 스키마 파싱 및 (`kafka_partition`, `kafka_offset`) 중복 제거 후, `direction`(`inbound`|`backend`)과 `target_service`(`user`|`admin`|`video`|`live`|`media`|`frontend`)를 부여해 `/silver/enshora/security/{alerts,connections}`에 저장한다.
- **3단계 Gold (`gold/security_gold.py`)**: KST 기준 서비스별·시간별 탐지/연결 요약, 룰(`sid`/`msg`)별 일/시간 집계, 인바운드 클라이언트 IP별 접속 요약을 `/gold/enshora/security/{hourly_summary,sid_daily,inbound_clients}`에 `overwrite` 저장한다.

## 3. 검증 · 호환성 · 롤백

- 단계별(1-1→1-2→1-3, 이후 2·3단계)로 로컬 단위 테스트 + `ruff` + `bash -n` 통과 후 `gw-01`에서 YARN 실데이터 적재를 순차 확인한다.
- **호환성**: 기존 운영 토픽·HDFS 경로(`/bronze/enshora/cdc`, `/silver/enshora/...`)·`submit.sh`·systemd 타이머를 변경하지 않는다.
- **롤백**: `submit_security.sh` 예약 중지 후 `/bronze/enshora/security`, `/silver/enshora/security`, `/gold/enshora/security`, `/checkpoints/enshora/security-bronze-v1` 삭제(기존 운영 데이터·서비스 무영향).

## 4. 인수 조건 (1단계 Bronze 우선)

- AC-01. `security_bronze.py` 단위 테스트(alert/conn 파싱, `log_type`/`sensor` 추출, checkpoint 증분 중복 없음)와 `ruff`, `bash -n submit_security.sh` 통과.
- AC-02. `gw-01`에서 `submit_security.sh security-bronze` 1차 실행 시 `/bronze/enshora/security`에 Parquet이 생성되고 YARN 앱 종료 후 컨테이너가 즉시 반납된다.
- AC-03. 2차 재실행 시 기존 오프셋을 중복 적재하지 않고 신규 메시지만 증분 저장되며, 기존 `bronze-raw`/`bronze-chat` YARN 앱은 무영향이다.
