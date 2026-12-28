# 크롤러 상품 저장의 서비스별 API 전환 — REVIEW

- 관련 계획 [008 PLAN](PLAN.md) · User DB 분리 [007 REVIEW](../007-msa-user-service/REVIEW.md)
- 상태 · 구현 및 격리 환경 검증 완료 · 팀 환경 전환 대기

## 구현

- 컬리·CJ더마켓·오아시스가 기존 상품과 이미지 대상을 User·Live API로 조회한다. 일반 적재·이미지 갱신·dry-run은 서비스 DB 계정 없이 실행한다. `--copies`는 전용 테스트 DB에서 실행한다.
- User API는 `enshora_user.products`를 변경한다. Live API만 `enshora_live.broadcast_products`에 연결을 생성하고, 기존 순서와 대표 상품을 보존한다.
- 로컬 작업 파일에 배치를 적재 전에 기록하고 User 응답의 상품 ID를 저장한다. Live 조회본 지연이나 연결 실패 이후의 재실행은 기존 상품 ID로 연결만 요청한다.
- 새 크롤러 엔드포인트는 기본 비활성화했다. 공개 HAProxy에서 차단하고 내부 TLS `8443`과 방화벽을 적용한 환경에서 활성화한다. 별도 크롤러 비밀번호·토큰 코드는 추가하지 않았다.

## 검증 결과

- 크롤러 Ruff 포맷 검사·린트 통과, 회귀 테스트 31개 통과. User 17개·Live 22개 테스트에 상품 전용 쓰기, 이미지 갱신, 연결 지연·재요청, 내부 경로 기본 비활성화를 포함했다.
- 격리 MariaDB 11.4.8에 공용 DB 없이 두 서비스를 구동했다. 상품 커밋 후 Live의 503 응답, 크롤러 재실행 시 연결만 호출, 연결 재요청 시 기존 순서 반환, 이미지 갱신 시 가격 보존을 확인했다.
- binlog에서 `enshora_user.products`와 `enshora_live.broadcast_products`의 별도 커밋을 확인했다. Live CDC 예시 이벤트를 재생해 User 상품 상세에 방송 링크가 나타나는 것도 확인했다.
- AC-01·AC-02는 로컬 회귀와 격리 환경에서 확인했다. AC-03의 실제 팀 MariaDB 10.11과 Debezium → Kafka → Live·User 조회본 및 MongoDB·Elasticsearch 연결은 대기 중이다.

## 운영 전환 전 확인

- HAProxy 서버에서 문법 검사와 공개 경로 차단을 검증한다. 크롤러 VM만 내부 포트에 접근할 수 있고 User·Live의 직접 포트는 게이트웨이로 제한되는 것을 확인한 뒤 API를 활성화한다.
- Live 운영 쓰기 인계 및 CDC를 이세훈·조경호와 확인한 뒤 크롤러 스케줄러를 전환한다. 운영 배포는 하지 않았다.

## 팀 환경 확인 · 2026-12-28 · PR #158

| 항목 | 확인 결과 | 남은 검증 |
| --- | --- | --- |
| CDC | 공용 `enshora`·`enshora_live` 소스와 상품 MongoDB·Elasticsearch Sink는 RUNNING. `enshora_user` 소스 미등록. | 전용 DB 상품·주문과 Live 방송 연결이 Kafka, 서비스 조회본, Admin, MongoDB·Elasticsearch에 반영되는지 확인. |
| HAProxy | 팀 게이트웨이의 User·Live 헬스는 200. 공개 크롤러 API 경로는 404, 내부 TLS `8443`은 연결 거부. 현재 SSH 자격으로 게이트웨이 설정 파일에 접근하지 못했다. | PR 설정의 `haproxy -c`, 공개 경로 403, 크롤러 VM에서 내부 포트 접근 및 타 호스트의 접근 제한 확인. |
| 크롤러 적재·재시도 | User Blue·Green 및 Live의 직접 포트에서 크롤러 경로는 404. 테스트 DB `testdb-01`의 SSH·MariaDB 접속은 시간 초과. | 팀 크롤러 VM에서 User 상품·이미지 저장, 조회본 지연 시 Live 연결 실패, 재실행 시 연결만 처리되는지 확인. |

- PR 코드로 띄운 로컬 HTTPS User·Live와 격리 MariaDB 11.4.8에서 컬리·CJ더마켓·오아시스 테스트 상품을 각각 1건씩 적재했다. 조회본이 없을 때 연결 503, 조회본 예시 이벤트 적용 후 같은 상품 ID로 연결만 재시도, 연결 중복 방지, 이미지 갱신과 가격 보존을 확인했다. 상품 3건·연결 3건·미처리 작업 0건을 확인했다.
- 팀 환경에는 테스트 데이터를 생성하지 않았다. 로컬 격리 테스트의 MariaDB 데이터·binlog와 크롤러 작업 파일이 담긴 임시 디렉터리를 삭제하고 경로가 사라진 것을 확인했다.
