# Admin DB 분리 검증

- Admin API, 집계 초기화, Kafka 소비자, Jenkins의 DB 점검이 `enshora_admin`만 사용한다. 목록 응답 필드와 페이지 계약은 유지했다.
- 목록을 기존 집계와 분리된 Kafka 그룹과 체크포인트에 적재한다. User 전용 DB의 상품·주문과 Live 전용 DB의 방송만 목록에 반영한다.
- Admin 테이블만 있는 격리 SQLite에서 로그인·대시보드·목록 조회, 준비 전 503, 중복·이전 오프셋 제외, 변경·삭제, 이전 공유 DB 이벤트 제외, 실패 시 행과 체크포인트의 롤백을 확인했다.
- User·Live·Admin 테스트 63개, 전체 백엔드 Ruff 포맷·린트, Jenkins 원격 Bash와 DB 점검 Python의 문법 검사가 통과했다.
- 기존 집계 초기화는 다시 실행해도 집계값을 유지한다. 신규 집계의 빈 초기화는 검증된 Kafka 스냅샷으로 재생할 수 있을 때만 실행한다.
- 초기 구현 검토 시점에는 enshora_user 커넥터가 없었다. 이후 PR #186으로 v2 상품·주문·주문상품 커넥터와 토픽이 준비됐다.
- 이 변경의 첫 구현 시점에는 팀 DB DDL, Kafka 오프셋, Jenkins 배포, HAProxy를 변경하지 않았다. 이번 승인된 v2 전환에서 Jenkins가 목록 DDL을 준비하고 Kafka 재생 완료를 검증한다.

- 2026-12-29 User CDC v2 커넥터는 enshora_user 상품·주문·주문상품을 발행하며 상시 실행 중이다. 상품·주문 v2 토픽을 처음부터 재생했을 때 각 파티션 low watermark는 0이고, 생성·수정·삭제 이벤트를 적용한 현재 상태는 세 테이블 모두 0건이었다. User 공개 상품 API도 빈 목록을 반환했다. PR #186의 운영 검증 기록은 초기 원본 0건과 v2 싱크 반영을 확인한다.
- Admin 목록 worker는 v2 User 상품·주문과 v1 Live 방송 토픽을 사용하도록 변경한다. 대시보드 집계 worker는 기존 v1 그룹을 유지한다.
- Jenkins 배포 시 Admin 목록 DDL을 멱등 적용하고, 새 목록 consumer가 모든 파티션 high watermark에 도달한 뒤 ready 표시를 기록하도록 추가했다. 주문 v2 로그가 최초 구축 시점부터 보존되지 않으면 배포를 중단한다. 목록 worker의 v2 source 매핑 및 ready 게이트 테스트를 포함해 전체 User/Admin/Live 63개 테스트와 Ruff 검사를 통과했다.
- (v2 전환 전 기록) 2026-12-29 Jenkins Admin #32는 PR #162의 `none` 태그로 배포를 생략했다. 현재 브랜치의 `admin_list_entries` 전환은 해당 빌드로 서버에 반영되지 않았다. `.167`·`.168` Admin health는 200이지만, Kafbat에는 목록 소비 그룹이 없어 실제 목록 API가 전용 DB 조회본을 쓰는지는 배포 후 확인해야 한다.
