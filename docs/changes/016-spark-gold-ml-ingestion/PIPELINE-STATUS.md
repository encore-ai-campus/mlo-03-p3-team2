# Enshora API·CDC·Spark 파이프라인 현황

## 1. 사용자가 이용할 때 API와 데이터가 어떻게 움직이나

| 사용자 행동 | 담당 서비스 | 데이터 처리 |
| --- | --- | --- |
| 상품 검색·상세 조회, 장바구니·주문 | User API :8000 | 상품·주문 원본은 enshora_user. ES는 상품 검색, Mongo는 상품 상세 조회본을 제공한다. 주문 생성과 결제 완료는 별도 상태다. |
| 라이브 입장·채팅·좋아요, 스튜디오 방송 종료 | Live API :8000 | enshora_live에 기록한다. studio_sessions의 종료 상태와 시각을 Debezium이 Kafka로 발행한다. |
| 다시보기·쇼츠 조회 | Video API :8200 | 영상 자산 메타데이터는 enshora_video, 미디어 파일은 저장소에 있다. Video 컨슈머는 방송 CDC로 자체 방송 카탈로그를 갱신한다. |
| 실시간 운영 현황, 방송 종료 통계 보기 | Admin API :8100 | 실시간 경로는 Admin Kafka 컨슈머가 만든 조회본을 읽는다. 종료 통계는 Spark가 JDBC로 적재하는 enshora_admin.admin_analytics_results를 조회해 화면에 제공한다. |

API가 각 서비스 MariaDB에 기록하면 kafka-01의 Debezium Connect가 변경을 발행한다. 같은 토픽의 여러 컨슈머 그룹은 각자의 오프셋으로 처리한다. Admin 화면은 HDFS 집계 결과를 요약 테이블에서 조회한다.

## 2. Kafka 토픽을 누가 가져가나

| 토픽 | 소비 경로 | Spark |
| --- | --- | --- |
| enshora.catalog.product.v2 | ES 상품 색인, Mongo 상품 상세 조회본, Admin 조회·집계 | 미구독 |
| enshora.catalog.product.v1 | 기존 상품 ES Sink, Live 상품 카탈로그 호환 계약 | 미구독 |
| enshora.live.broadcast.v1 | Admin·User·Video 방송 조회본 | Raw Bronze |
| enshora.live.broadcast-product.v1 | User 방송–상품 조회본 | 미구독 |
| enshora.live.studio-session.v1 | 실환경 Live Debezium 발행 확인, Spark 종료 대상 판단 | Raw Bronze |
| enshora.live.chat.v1 | Admin 실시간 채팅 집계 | Chat Bronze |
| enshora.live.like.v1 | Admin 실시간 좋아요 집계 | 미구독 |
| enshora.live.viewer.v1 | Live 직접 발행 계약 | 미구독 |
| enshora.commerce.order.v2 / order-item.v2 | Admin 주문 조회·집계, Spark 결제 통계 | Raw Bronze |
| enshora.video.asset.v1 | Video 자산 CDC. ES·User 경로는 문서상 계약이며 운영 검증이 남아 있다. | Raw Bronze |

운영 Connect에서 확인한 Sink는 상품 v2 ES·Mongo와 상품 v1 ES다. 회원 테이블은 확인한 User CDC 대상에 포함되지 않는다. 상품별 분석에 필요한 경우 상품 v2와 방송–상품 관계를 추가한다. 시청·클릭 분석에는 별도 행동 이벤트 계약을 정의한다.

## 3. 데이터레이크와 감성 모델

~~~text
서비스 DB → Debezium → Kafka
                         ├ ES·Mongo·서비스 조회본
                         ├ Admin 실시간 집계 → Admin API → 운영 화면
                         └ Spark Streaming → HDFS Bronze
                              → Silver 표준화 → 방송별 Gold
                              → Admin DB → Admin API → 통계 화면
~~~

- Bronze는 gw-01에서 제출한 Spark 앱이 YARN에서 Kafka를 연속 소비하고 HDFS에 체크포인트를 기록한다. systemd가 2분마다 상태를 확인해 중단된 앱을 재제출한다.
- Silver는 일반 CDC를 엔터티 키별 최신 상태로 표준화한다. 채팅은 별도 Bronze에서 Gold가 읽는다. 학습용으로 메시지 단위 정제·검수 데이터를 추가한다.
- Gold의 조회 단위는 방송 × KST 일자다. 결제 완료 수량·금액과 주문 생성 수량은 별도 지표로 정의한다. 환불·결제일 정정은 원본 결제일 이력과 품목 연결에 의존한다. 필요하면 방송·날짜·상품 차원과 집계 테이블을 추가한다.
- 감성사전과 머신러닝은 팀 결정으로 보류 중이다. 아래 두 항목은 재개할 때 검토할 방안이다.
- 감성 사전은 약한 라벨 후보에 쓰고 사람 검수 데이터를 정답으로 확보한다. 방송 전체를 한 데이터 세트에 배정하고 시간순으로 학습·검증·고정 테스트를 분리한다.
- 종료 방송마다 원천 데이터를 누적한다. 라벨 기준량이 쌓이면 후보를 학습하고 Macro F1과 클래스별 Recall을 확인한다. 통과 모델을 승인한 뒤 새 방송에 적용한다. 판매자 화면을 제공할 경우 자기 방송만 조회 가능하게 권한을 연결한다.

## 확인된 범위와 남은 과제

| 영역 | 현재 상태 | 남은 작업 |
| --- | --- | --- |
| Bronze | Raw·Chat 수집, 체크포인트와 자동 점검 등록 확인 | 수집 중단 후 복구 리허설, Kafka lag·실패 알림 |
| 예약 Gold | `gw-01`의 systemd 타이머가 매시 0분·30분에 운영 Gold를 실행한다. 운영 스크립트와 systemd 타이머·서비스는 [pipeline/script/](../../../pipeline/script/README.md)에 있다. | 서비스 실행 로그와 JDBC 출력 행 수를 대조하고 필요 시 실패 알림을 구성한다. |
| 운영 Admin DB·화면 | 15:02 배치 기준 `enshora_admin.admin_analytics_results` 11행을 확인했다. 방송 키 115는 결제 11개·1,044,900원으로 User 주문 원본과 일치하며 환불 58,500원은 집계에서 제외됐다. 방송 4411의 채팅 505건과 4412의 8건도 Live 원본과 일치한다. | 로그인 후 `/analytics` 화면 수치 확인이 남았다. |
| KNU·모델 | 보류. 원본 형식 지원 수정은 이번 변경에서 제외했고 운영 모델 학습·승인은 미구현 | 재개 시 사전 이용 조건·대체 모델 비교, 사람 라벨, 고정 평가 데이터, 재학습 및 승인 |
| 운영 보존·권한 | 채팅 원문과 체크포인트는 HDFS에 유지 | 영상 삭제 연계·원문 TTL 검증, 운영 전용 최소권한 JDBC 계정으로 전환 |

## Git 확인

- 초기 feat/spark-gold-ml-ingestion은 원격에 있고 PR #219로 main에 병합됐다.
- 후속 복구 코드(fix/spark-gold-recovery)는 PR #250으로 main에 병합됐다. 운영 스크립트와 systemd 타이머·서비스는 PR #270으로 [pipeline/script/](../../../pipeline/script/README.md)에 반영됐다. gw-01에서 실행 중인 `submit.sh`·`gold_batch.py`·`knu_lexicon.py`는 main과 일부 다르며, 차이는 같은 문서에 적었다.

참고 경로는 SPEC.md, docs/08-infra-hardware.md, docs/kafka/, pipeline/spark/topics.py, 같은 폴더의 REVIEW.md다.
