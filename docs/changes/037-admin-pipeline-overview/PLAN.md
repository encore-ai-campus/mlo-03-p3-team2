# 관리자 데이터 처리 현황·저장 용량 경고 — PLAN

- 위험도: R2 | 담당: 이자연 | 상태: 구현 완료·배포 전 ([REVIEW](REVIEW.md)) | 공유: 조경호(MinIO 조회 토큰, 용량 확보)

## 1. 목적과 범위
- 목적: `데이터 처리` 화면에서 어떤 작업이 어떤 순서로 도는지, 어디서 멈췄는지, 저장 공간이 충분한지 바로 알 수 있게 한다.
- 현재: HDFS·YARN·Spark를 서버별로 보여 준다. 작업 순서와 성공·실패를 알 수 없고 MinIO 용량은 없다.
- 제외 범위: 매출·채팅 통계 화면(029), 작업 재실행 버튼, 외부 알림, Kafka에 밀린 메시지 수, 과거 실행별 저장 건수, 하이라이트 제작, `pipeline/`·`infra/` 수정.

## 2. 화면 (`데이터 처리`)
- **단계**: 변경 수집 → 원본 저장 → 데이터 정리 → 통계 계산 → 화면 반영. 단계마다 하는 일, 주기, 상태, 마지막 시각을 표시한다.
- **최근 집계 실행**: 정리·계산 작업의 최근 5회를 성공·실패·실행 중·미실행으로 표시한다.
- **영상 저장 공간**: 녹화 서버 `.173`, MinIO 노트북 `.161`·`.162`를 따로 표시한다. 흐름의 하이라이트는 `예정`으로만 적는다.
- 색상과 함께 글자를 표시한다. 기존 클러스터 현황과 저장한 모니터링은 아래에 유지한다.

## 3. 변경 계약
- 새 API `GET /api/admin/pipeline/overview`(관리자 인증 필수): `checked_at`, `steps[]`, `runs[]`, `storages[]`. 기존 `/status`는 바꾸지 않는다. DB 변경은 없다.

| 항목 | 읽는 곳 | 판단 |
| --- | --- | --- |
| 변경 수집 | Kafka Connect의 `enshora-live-mariadb-source`, `enshora-user-mariadb-source` | 커넥터와 태스크가 모두 `RUNNING`이면 정상, 태스크가 없으면 중단. 테스트용 커넥터는 제외 |
| 원본 저장 | YARN 태그 `enshora-bronze-raw-v1`, `enshora-bronze-chat-v1` | 둘 다 `RUNNING`이면 실행 중. 실제 저장 여부까지 보장하지 않음 |
| 정리·계산 | YARN 이름 `Enshora Silver compaction`, `Enshora Gold broadcast batch` | `finalStatus`로 성공·실패 구분. 마지막 성공이 60분을 넘으면 지연 |
| 화면 반영 | `admin_analytics_results.gold_updated_at` | 마지막 성공한 계산의 시작~종료 사이에 갱신된 행 수. 0건이면 `확인 필요`(대상 방송 없음 또는 저장 누락) |
| MinIO 용량 | 노드별 `/minio/metrics/v3/system/drive` | `used ÷ total`. 한 노드의 두 볼륨은 같은 C 드라이브이므로 합치지 않고 큰 값을 사용 |
| 녹화 서버 용량 | Prometheus의 `.173` `/` 디스크 | 최근 5분의 마지막 값 사용 |

- 용량 기준: 70% 이상 노란불 `주의`, **80% 이상 빨간불 `위험`**. 한 대라도 80% 이상이면 화면 맨 위에 경고한다.
- 한 곳의 조회가 실패하면 그 항목만 `조회 실패`로 표시한다. 0이나 정상으로 바꾸지 않는다.
- 새 환경변수: `ADMIN_KAFKA_CONNECT_URL`, `ADMIN_PROMETHEUS_URL`, `ADMIN_MINIO_URLS`, `ADMIN_MINIO_METRICS_TOKEN`(비밀값). 토큰은 화면 응답과 로그에 넣지 않는다.

## 4. 인수 조건 (AC)
- AC-01: 다섯 단계의 상태와 마지막 시각이 실제 YARN·Kafka Connect 값과 같다.
- AC-02: 정리 작업이 실패하면 `실패`, 뒤의 계산 작업은 `미실행`으로 나온다.
- AC-03: 계산은 성공했지만 반영이 0건이면 정상으로 표시하지 않는다.
- AC-04: 69.9%는 정상, 70%와 79.9%는 주의, 80%는 위험으로 나온다.
- AC-05: MinIO 한 대가 꺼져도 다른 노드와 작업 현황은 계속 나온다.
- AC-06: 로그인하지 않으면 `401`이고, 응답에 토큰과 내부 주소가 없다.

## 5. 작업 순서 · 수정 파일
1. **준비**: 조경호에게 관리자 계정이 아닌 MinIO 지표 조회용 토큰을 받는다. Admin 서버 두 대에서 새 주소에 접속되는지 확인한다.
2. **PR 1 (API)**: `backend/admin/analytics/overview.py`(신규), `router.py`, `repository.py`, `config.py`, `.env.example`, `tests/test_admin_api.py`
3. **PR 2 (화면)**: `frontend/src/features/admin/`의 `api/analytics.js`, `data/pipelineOverview.js`와 테스트(신규), `components/PipelineFlow.vue`·`StorageCapacity.vue`(신규), `AdminPipelinePanel.vue`
4. 배포 후 `REVIEW.md`를 작성하고 `SPEC.md`의 API 설명을 갱신한다.

## 6. 검증 · 복구
- `AGENTS.md` 5장의 백엔드·프론트 명령을 실행하고 PC·모바일에서 로딩·빈 상태·일부 실패를 확인한다.
- 사전 확인(2026-12-30, 개발 PC에서 읽기만 함): 최근 정리·계산 각 5회 `SUCCEEDED`, 대상 커넥터 2개 `RUNNING`, 사용률 `.161` 86.2%·`.162` 83.9%·`.173` 57.6%. 배포하면 MinIO 두 대는 바로 빨간불이 된다.
- 한계: YARN을 재시작하면 이전 실행 기록이 사라질 수 있다. 기록이 5회보다 적으면 있는 만큼만 표시한다.
- 복구: 화면 PR과 API PR을 순서대로 되돌린다. 기존 API와 데이터에는 영향이 없다.
