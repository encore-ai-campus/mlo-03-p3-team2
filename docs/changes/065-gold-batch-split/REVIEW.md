# `gold_batch.py` 분리와 `spark/` 폴더 정리 — REVIEW

- 관련 PLAN: [PLAN.md](PLAN.md) · 2026-12-31 KST · 구현·로컬 검증 완료, `gw-01` 반영 전

## 1. 검증 결과
| 조건 | 결과 | 근거 |
| --- | --- | --- |
| AC-01 함수 본문 | 통과 | 옮긴 함수의 본문이 이동 전과 같다. `materialize_chat`만 둘로 나눴고 처리 순서는 그대로다. |
| AC-02 제출 | 통과 | 가짜 `spark-submit`·`yarn`으로 비교했다. Bronze 제출 2종은 완전히 같다. Gold는 앱 경로와 묶음의 `hdfs.py`·`chat_silver.py` 추가만 다르다. |
| AC-03 집계 결과 | 로컬 통과 | 같은 합성 CDC로 Silver → Gold 미리보기를 2회씩 실행했다. 채팅 Silver 8행, 채팅 Gold 3행, 통합 Gold 6행이 이동 전후 모두 같다(실행 시각 제외). `gw-01` 비교는 남았다. |
| AC-04 폴더 정리 | 통과 | `pipeline/spark/`를 없애고 안내를 [script/README.md](../../../pipeline/script/README.md)로 합쳤다. |

- AC-03 합성 데이터에는 결제·환불·취소, 채팅 수정·삭제·공백·전화번호 마스킹, 좋아요 취소, 시청·상품 조회 중복, 재처리 기간이 지난 방송을 넣었다.
- `ruff check`·`ruff format --check`, `bash -n submit.sh`, 묶음 ZIP에서 새 모듈 import 통과
- 회귀 테스트(Spark 4.1.4 로컬): `test_chat_medallion.py` 2건, `test_unified_gold.py` 1건, `check_gold.py` 통과
- 로컬 실행에는 Windows용 임시 파일시스템 어댑터를 썼고 저장소에는 넣지 않았다.

## 2. 리뷰 · 보완 내역
- `submit.sh`가 바뀌어 Bronze 제출 파일도 갱신되지만 제출 내용은 같다. 실행 중인 Bronze 앱은 재시작하지 않는다.
- 지난 작업 문서에 적힌 당시 경로는 기록이므로 두고, 깨지는 링크(047)만 고쳤다.

## 3. 남은 과제 · 공유 사항
- 전희정 확인: 채팅·감성 코드, 새 묶음에서 KcELECTRA 실제 실행. 로컬 테스트는 모델 대신 가짜 분류기를 썼다.
- KcELECTRA 운영 반영(047)과의 순서 합의
- `gw-01` 시험 폴더 비교와 서버 반영(PLAN 4장, 별도 승인). 반영 전까지 서버는 `spark/gold_batch.py`로 계속 실행된다.
