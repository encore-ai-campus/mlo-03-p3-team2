# 패시브 IDS 보안 메달리온 파이프라인(Bronze · Silver · Gold) — REVIEW

- 위험도 R3 · 담당 조경호 · 검증일 2026-12-31 · 계획서 [PLAN.md](PLAN.md)

## 1. 구현 요약

- **공통 (`pipeline/common/topics.py`)**: `SECURITY_NETWORK_TOPIC = "enshora.security.network.v1"` 추가 (`RAW_TOPICS` 미변경으로 기존 CDC Bronze 체크포인트 보존).
- **Bronze (`pipeline/bronze/security_bronze.py`)**: Structured Streaming + `trigger(availableNow=True)` 기본(실행 후 YARN 컨테이너 즉시 반납, `continuous` 옵션 유지). 순수 Spark SQL(`get_json_object`)로 `sensor`·`log_type`(`alert`|`conn`|`unknown`)을 추출해 `/bronze/enshora/security`(`ingest_date`, `log_type` 파티션)와 `/checkpoints/enshora/security-bronze-v1`에 증분 저장.
- **Silver (`pipeline/silver/security_silver.py`)**: (`kafka_partition`, `kafka_offset`) 중복 제거, `from_json`으로 `@timestamp` 및 Snort 점 포함 키(`id.orig_h` 등) 파싱, 멀티캐스트·링크로컬 노이즈(`fe80::*`, `ff02::*`, `224.*`, `239.*`, 포트 `5353`/`5355`) 부정 필터 제거, `direction`(`backend`|`inbound`|`other`) 및 Enshora `target_service`(`user`|`admin`|`video`|`live`|`media`|`frontend`|`edge`) 분류 후 `/silver/enshora/security/{alerts,connections}` 저장.
- **Gold (`pipeline/gold/security_gold.py`)**: KST 기준 `/gold/enshora/security/{hourly_summary,sid_daily,inbound_clients}` 3개 테이블 `overwrite` 집계.
- **실행 스크립트·테스트 (`pipeline/script/submit_security.sh`, `pipeline/validation/tests/test_security_medallion.py`)**: 기존 `submit.sh`와 분리해 `bronze|silver|gold|all` 독립 실행(stage별 `flock` 잠금 및 YARN 태그 중복 실행 방지), 6개 단위·Spark 변환 테스트 작성.

## 2. 검증 결과

- **정적 검증**: `ruff format --check` · `ruff check` (`topics.py`, `security_bronze.py`, `security_silver.py`, `security_gold.py`, `test_security_medallion.py`) 통과, `bash -n pipeline/script/submit_security.sh` 및 LF 줄바꿈·`git diff --check` 통과.
- **`gw-01` PySpark 단위 테스트 (`Spark 4.1.4` / `Java 17`)**: Bronze·Silver·Gold **6건 전부 통과**.
- **`gw-01` YARN 실데이터 E2E 검증 (`submit_security.sh`)**:
  - **Bronze**: 1차 적재(`application_1798630084154_0093`, 19초 `SUCCEEDED`) + 2차 증분 재실행(`application_1798630084154_0094`) 후 `TOTAL_ROWS=99,778` / `DISTINCT_PART_OFFSET=99,778` / `DUPLICATES=0` (`alert` 4건, `conn` 99,774건).
  - **Silver**: `connections` 99,774건 → **95,021건**(잡음 **4,753건** 자동 제거), `alerts` **4건**(`sid 1000001~1000004`, `target_service=user`), `backend` 6개 서비스 + `inbound/edge` 2,604건 분류 확인.
  - **Gold (`submit_security.sh all`)**: `hourly_summary`(시간대×서비스별 경보·연결·송수신량), `sid_daily`(4건), `inbound_clients`(7개 클라이언트 IP) 정상 생성.
  - **자원·호환성**: 전 단계 종료 후 YARN 컨테이너 즉시 반납, 기존 `Enshora bronze-raw`·`Enshora bronze-chat` 정상 유지.

## 3. 협업 공유 및 후속 작업

- **어드민 담당자(이자연) 협의 예정**: Gold 3개 테이블의 `enshora_admin` DB 적재(DDL·API·관리자 보안 탭) 여부 및 `gw-01` systemd 타이머(`:05/:20/:35/:50` 15분 주기 등, 기존 `0분·30분` 운영 Gold 배치 회피) 활성화 여부 확정 후 별도 작업으로 진행.
- **라이브/파이프라인 담당자(이세훈) 공유**: `submit.sh` 미수정, `submit_security.sh` 독립 분리 및 `availableNow=True`로 주 서비스 YARN 자원 경합 방지.
