# ai_ready

Gold를 모델 학습용 데이터로 가공하는 코드를 두는 곳입니다.
**현재 보류 중이며 구현된 코드는 없습니다.**

## 후보: 채팅 감성 분석

- 입력: Gold 분석용 채팅 메시지(한 행 = 메시지 1건). 아직 없으므로 시작할 때 `gold/`에 추가합니다. 지금 Gold는 방송·날짜별 합계라 메시지별 학습에 쓸 수 없습니다.
- 출력: 사람이 검수한 라벨을 붙이고 학습용·평가용으로 나눈 데이터
- 시작 전 필요한 것: 감성사전 이용 조건 확인, 사람이 검수한 라벨, 고정 평가 데이터
- 주의: 채팅 원문이 들어가므로 HDFS 접근 권한을 채팅 Silver와 같게 제한합니다.
- 기존 검토 내용: [016 회의 검토안](../../docs/changes/016-spark-gold-ml-ingestion/MEETING.md), [파이프라인 현황](../../docs/changes/016-spark-gold-ml-ingestion/PIPELINE-STATUS.md)

시작하기로 정해지면 `docs/changes/`에 새 `PLAN.md`를 만들고 [INTENT.md](../../INTENT.md)의 범위도 함께 고칩니다.
