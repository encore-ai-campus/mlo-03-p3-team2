# 관리자 Kafka 실시간 대시보드 검토

## 구현 결과

- 관리자 DB에 source baseline, 엔티티 상태, topic·partition checkpoint를 저장하고 Kafka DB 커밋 후 broker offset을 동기 커밋한다.
- Dashboard API가 관리자 DB projection을 읽고 채팅·좋아요와 최근 Kafka 처리 지연을 반환한다. 관리자 화면은 2초마다 갱신한다.
- Jenkins가 관리자 API와 Kafka worker의 systemd unit을 설치하고 재시작한다. `BOOTSTRAP_ADMIN_REALTIME` 선택 시에만 최초 테이블 생성과 source baseline 적재를 실행한다.
- 결제 완료 매출은 paid 주문의 `total_amount`로 집계한다. order-item projection은 별도 저장하고 현재 매출에 중복 합산하지 않는다.

## 로컬 검증

- `python -m ruff format --check user admin video live` — 통과 (77 files)
- `python -m ruff check user admin video live` — 통과
- `python -m pytest user/tests -q` — 통과 (10 passed)
- `python -m pytest admin/tests -q` — 통과 (14 passed)
- Frontend Node test runner — 통과 (38 passed)
- Vite production build — 통과
- Jenkins HAProxy health 검사 Python 코드 — 구문 검사, 정상 health 응답, 불일치 진단 로컬 확인 통과

검증은 Windows 개발 환경에서 실행했다. 기존 Starlette `httpx` deprecation warning 1건은 남아 있다.

## 운영 적용 전후 확인

- 아직 운영 DB 초기화, Jenkins 실행, systemd worker 기동, Kafka consumer group 연결은 수행하지 않았다.
- HAProxy health 검사에서 f-string 안의 작은따옴표가 셸 문자열을 끊어 `NameError`가 발생하던 문제를 수정했다. 상태·서비스·색상을 변수로 읽어 진단 문자열에 사용한다. 운영 Jenkins 재실행은 아직 확인하지 않았다.
- 최초 Jenkins 실행 시 `BOOTSTRAP_ADMIN_REALTIME`을 선택해야 관리자 DB schema와 baseline이 준비된다. 이는 관리자 DB에 신규 테이블을 추가하고 source 데이터를 복사한다.
- 배포 후 두 FastAPI 서버에서 worker 상태를 확인하고 Kafbat consumer group lag를 대조한다.
- 실제 채팅·좋아요 변경 후 5초 이내 Dashboard 반영은 운영에서 측정해야 한다. 결제 완료 주문 토픽에 테스트 가능한 실제 이벤트가 없으면 매출 E2E도 미검증으로 남긴다.

## 호환성 및 롤백

- 원본 테이블은 변경하지 않고 관리자 DB에 `admin_realtime_*` 신규 테이블만 추가한다.
- 장애 시 HAProxy를 이전 관리자 API 슬롯으로 복귀시키고 worker를 중지한다. Dashboard API와 frontend는 같은 버전으로 함께 롤백한다.
- 롤백 중 새 집계 테이블이나 offset checkpoint를 삭제하지 않는다.
