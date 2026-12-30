# 주문 상태·방송별 상품 조회 기록 — REVIEW

- 관련 계획은 [PLAN.md](PLAN.md), 이슈는 [#245](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/245)다.

## 검증 결과

- `python -m ruff format --check user admin video live`와 `python -m ruff check user admin video live` 통과.
- `python -m pytest user/tests -q` 30개, `python -m pytest admin/tests -q` 29개 통과. Admin 테스트에 Python SQLite 날짜 변환 deprecation 경고 6건이 있다.
- 프론트 `npm run test` 53개, `npm run build` 통과.
- 로컬 Chrome에서 실제 User API와 격리 MariaDB를 연결했다. 라이브 방송 응답과 반복 영상은 테스트 자료로 공급해 장바구니를 열고 결제해도 동일 영상이 재생되는 것을 확인했다. 결제 응답을 한 번 끊은 뒤 재시도해도 주문 한 건만 저장됐고, 장바구니 비우기·구매 상품 유지·환불 시각 표시를 확인했다. 방송에서 상세를 두 번 열고 첫 조회 요청의 재전송을 유도해 두 건만 저장되며 직접 유입은 집계되지 않는 것을 확인했다.
- AC-01 API 검증 완료. 테스트 결제 시 주문·품목을 저장하고 장바구니를 비운다. 금액 변경·품목 저장 실패 시 장바구니를 보존하며, 재시도·취소·환불·소유권·처리 시각을 확인했다.
- AC-02 API 검증 완료. 동일 조회 UUID 재전송은 한 건, 새 조회 UUID는 새 건으로 기록된다. 잘못된 연결과 조회 ID 재사용 충돌을 확인했다.
- AC-03 DB 검증 완료. 격리 MariaDB 10.11.18에서 새 DB 생성, 기존 주문을 포함한 DB에 변경 SQL 두 번 적용, 여러 회원 동시 결제, 같은 회원의 동일 요청 재전송과 조회 중복 방지를 확인했다. 커넥터 예시 JSON 파싱을 확인했다.

## 리뷰 · 보완 내역

- 결제 요청 ID의 사전 잠금 조회를 유일 키 기반 삽입으로 바꿨다. 격리 MariaDB에서 서로 다른 회원의 동시 결제를 다시 검증해 잠금 충돌이 해소된 것을 확인했다.
- 결제는 기본 비활성이며 데모 환경에서 `TEST_PAYMENT_ENABLED=true`로 활성화한다. 기존 주문의 처리 시각·결제 유형은 nullable로 보존하고 환불 후 최초 결제 시각을 유지한다.

## 남은 과제 · 공유 사항

- 기존 화면 구성에 맞춰 장바구니 결제·취소/환불 버튼과 방송별 상품 상세 링크를 연결했다. 주문 내역은 기존 상태·처리 시각 표시를 사용하며, 결제 대기 주문 취소는 User API로 검증했다.
- 조경호와 조회 토픽, 테스트 결제 표시와 환불 집계 기준을 확인한다. 운영 DB SQL 적용과 Kafka/Spark 연동 검증은 배포 단계에서 진행한다.
