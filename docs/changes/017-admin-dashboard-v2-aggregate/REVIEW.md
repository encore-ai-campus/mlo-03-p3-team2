# Admin 대시보드 User v2 집계 검토

- 상품·주문·주문품목 집계 worker를 User v2 토픽으로 변경했다. 방송·채팅·좋아요는 Live v1을 유지한다.
- v2 상품·주문·품목을 별도 Admin projection에 저장해 기존 v1 데이터와 같은 숫자 ID가 겹쳐도 집계가 섞이지 않는다.
- 최초 재생이 끝나기 전에는 기존 수치를 표시한다. 주문 또는 주문품목 최초 이력이 만료됐거나 Kafka 재생이 끝나지 않으면 Jenkins 전환을 중단한다.
- v2 source DB/table이 계약과 다르면 해당 레코드의 DB 상태와 checkpoint를 함께 롤백한다.
- 기존 v1 projection·metrics·checkpoint 및 원본 DB 데이터는 수정하거나 삭제하지 않는다. 이전 worker로 롤백할 수 있다.
- Admin 테스트 23개, User 테스트 18개 통과. 백엔드 Ruff 포맷 검사와 린트 통과.
- Jenkins에 들어간 새 worker 명령의 Bash 문법 검사를 통과했다.
- 실제 Jenkins 배포, HAProxy 전환 및 서버의 상단 집계 결과는 이 작업에서 실행하지 않았다.

## 배포 재시도

- PR #193은 `92598899`로 main에 병합됐지만 `jenkins/merge/193/none` 태그로 기록됐다. Jenkins Admin #90은 `admin` 라벨이 없어 배포를 건너뛰었다.
- 이 후속 문서 PR에는 `admin` 라벨을 붙여 현재 main의 Admin 배포를 다시 트리거한다.
- Jenkins 배포 뒤 실제 상품·주문 이벤트와 상단 대시보드 반영 결과를 이 기록에 추가한다.
