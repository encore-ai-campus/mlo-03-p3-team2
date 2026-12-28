# 관리자 Kafka 실시간 대시보드

- 담당: 관리자 백엔드·프론트엔드
- 위험도: R3 (Kafka 소비자, 관리자 조회 모델, 시스템 서비스 배포)
- 선행: 관리자 UI #145 배포 완료. `/api/broadcasts` 분리는 이 작업 범위에서 제외.

## 목적 및 계약

- `enshora-admin-realtime-v1` 그룹으로 product, broadcast, chat, like, order, order-item CDC 토픽을 소비한다.
- 실제 메시지는 Kafka Connect JSON converter의 Debezium envelope(`before`, `after`, `op`, `source`)로 처리한다.
- 원본 DB 스냅샷을 관리자 DB에 기준선으로 적재하고, Kafka 보존 이벤트를 재생해 엔티티 상태가 더 새로울 때만 반영한다.
- `admin_realtime_offsets`에 토픽·파티션별 마지막 offset만 저장해 같은 partition의 재전달을 차단한다.
- chat은 `message_id`, like는 `(broadcast_id, user_id)`와 `tap_count` 상태를 기준으로 갱신한다.
- 결제 완료 매출은 `orders.status = 'paid'`인 주문의 `total_amount`로 집계한다. 주문 품목은 별도 상태 테이블에 저장하며 현재 주문 매출에 다시 더하지 않는다.
- SQL 반영을 커밋한 뒤 Kafka offset을 동기 커밋한다.
- `/api/admin/dashboard`는 기존 응답 필드를 유지하고 관리자 DB 투영값으로 계산하며 채팅·좋아요 지표와 최근 처리 지연을 추가한다. 화면은 2초 간격으로 재조회한다.

## 구현 및 검증

- #151 이후 Green 기동 실패 대응(R3). systemd 실행 모듈이 app.main:app인 경우에만 새 릴리스 안에 user.main을 불러오는 호환 파일을 만든다. 시스템 유닛과 기존 릴리스는 유지한다.
- backend와 admin을 다시 배포하고 공개 주문 및 Kafka 이벤트를 대조한다. 기동 실패 시 전환하지 않고 기존 Blue를 유지한다.

- backend도 복합 태그에서 독립된 backend 라벨을 인식하도록 변경한다. admin·frontend·backend가 함께 지정된 경우 세 잡의 실제 Deploy 실행을 확인한다.
- 실패 시 서비스별 기존 색상을 유지하거나 해당 맵만 이전 색상으로 복귀한다. 관리자 집계와 체크포인트는 보존한다.

- 개발용 통계 예시는 scripts/db에서 별도 더미 DB에만 생성한다. 기존 DDL을 재사용하고 초기화 표시와 Kafka offset은 기록하지 않는다.

- 관리자 DB에 재생 가능한 Kafka 중복 방지·투영 테이블을 추가하고 원본 데이터를 기준선으로 적재한다.
- `backend/admin/realtime/`에 컨슈머와 초기화 명령을 두고 systemd worker로 배포한다.
- 관리자 화면에 채팅·좋아요·결제·매출 지표와 마지막 처리 지연을 표시한다.
- 테스트에서 중복 offset, 중복 chat, like c/u/r/d, 같은 timestamp의 주문 상태 전이, 중복 주문 품목을 검증한다.
- 운영 검증은 실제 chat/like/order 변경부터 화면 반영까지 5초 이내인지 측정한다.
- 현재 Kafka UI에서 chat·like 토픽은 각각 3개 메시지, order·order-item은 0개이며 Admin consumer group은 없다. 실제 매출 E2E는 주문 이벤트가 발생한 뒤 확인한다.
- 최초 적용은 운영 DB 변경 승인 후 관리자 DB에 002_admin_realtime.sql을 적용하고 별도 bootstrap 명령으로 원본 기준선을 한 번 적재한다.
- Jenkins는 초기화 완료 여부만 조회한다. 배포 실패 시 전환과 전환 후 검증을 건너뛴다.
- 호환성: admin 계정 테이블과 원본 서비스 DB 스키마를 수정하지 않고 관리자 DB에 신규 테이블만 추가한다.
- 롤백: worker를 중지하고 대시보드를 기존 원본 DB 조회로 되돌린다. 신규 집계 테이블과 소비 offset은 유지한다.
