# Admin DB 분리 검증

- Admin API, 집계 초기화, Kafka 소비자, Jenkins의 DB 점검이 `enshora_admin`만 사용한다. 목록 응답 필드와 페이지 계약은 유지했다.
- 목록을 기존 집계와 분리된 Kafka 그룹과 체크포인트에 적재한다. User 전용 DB의 상품·주문과 Live 전용 DB의 방송만 목록에 반영한다.
- Admin 테이블만 있는 격리 SQLite에서 로그인·대시보드·목록 조회, 준비 전 503, 중복·이전 오프셋 제외, 변경·삭제, 이전 공유 DB 이벤트 제외, 실패 시 행과 체크포인트의 롤백을 확인했다.
- User·Live·Admin 테스트 57개, 전체 백엔드 Ruff 포맷·린트, Jenkins 원격 Bash와 DB 점검 Python의 문법 검사가 통과했다.
- 기존 집계 초기화는 다시 실행해도 집계값을 유지한다. 신규 집계의 빈 초기화는 검증된 Kafka 스냅샷으로 재생할 수 있을 때만 실행한다.
- 팀 Kafka Connect에는 공유 `enshora`와 Live 커넥터가 있고 `enshora_user` 커넥터는 확인되지 않았다. 최근 상품·주문 메시지의 원본은 공유 `enshora`였다. 실제 전환 전 User 스냅샷, 소비 지연, 목록 표본을 대조해야 한다.
- 팀 DB에 DDL을 적용하거나 Kafka 오프셋, Jenkins 배포, HAProxy를 변경하지 않았다. 전환 절차는 [Kafka 가이드](../../kafka/admin.md)에 정리했다.
- 2026-12-29 Jenkins Admin #32는 PR #162의 `none` 태그로 배포를 생략했다. 현재 브랜치의 `admin_list_entries` 전환은 해당 빌드로 서버에 반영되지 않았다. `.167`·`.168` Admin health는 200이지만, Kafbat에는 목록 소비 그룹이 없어 실제 목록 API가 전용 DB 조회본을 쓰는지는 배포 후 확인해야 한다.
- Kafka Connect에는 공유 `enshora`와 `enshora_live` 소스만 실행 중이고, `enshora_user` 상품·주문 소스는 smoke 테스트 커넥터만 중지 상태다. 이 데이터 소스를 준비하고 검증된 초기 스냅샷을 적재하기 전에는 Admin 전용 조회본이 상품·주문을 채울 수 없다.
