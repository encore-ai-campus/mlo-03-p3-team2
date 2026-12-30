# User 상품 조회 CDC 운영 연결 — REVIEW

- 운영 Connect 설정 검증 오류 0건. 적용 후 connector와 task 0 모두 RUNNING이며 캡처 목록과 토픽 라우팅을 다시 조회했다.
- Kafka에서 파티션 1개, 복제 계수 1, `cleanup.policy=delete`, `retention.ms=604800000`을 확인했다.
- 운영 User API `POST /api/product-views` 응답 204. 상품 1001663, 방송 1729, `view_id=0b5fba64-2bd9-4ee1-a622-5911a8ead84f`의 INSERT 이벤트(`op=c`)를 파티션 0, 오프셋 2에서 확인했다. 원본 시각과 상품·방송 ID가 포함됐다.
- 같은 요청을 재전송해 204를 받았고 15초간 같은 UUID의 추가 Kafka 이벤트가 없었다.
- 토픽 생성 스크립트에 정책을 반영했다. User 커넥터 예시는 이미 동일한 테이블과 라우팅을 정의한다.
- 기존 행 백필은 집계 소비 경로 준비 후 진행한다. 원본 조회 시각을 유지하고 실시간 CDC와 기간을 일부 겹쳐 추출해 `view_id`로 중복 제거한다. 방송·조회일별 원본 건수와 대조한다.
