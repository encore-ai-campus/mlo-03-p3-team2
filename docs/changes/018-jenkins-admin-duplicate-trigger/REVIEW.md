# Admin Jenkins 중복 배포 이벤트 방지 — REVIEW

- 관련 PLAN: [PLAN.md](PLAN.md) | PR: [#199](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/199) | 병합 커밋: `8959489`

## 검증 결과
- `git diff --check`: 통과
- Jenkins #101은 main 푸시로 SHA `895948917079d49849737042895f5f59e2d8ef4a`를 green에 배포하고, HAProxy 확인 뒤 SHA 완료 기록을 남겼다.
- Jenkins #102는 GitHub Actions 태그 푸시로 같은 SHA를 다시 받았고, 중복 안내를 출력한 뒤 Package·Select Target·Deploy·Switch HAProxy·Verify HAProxy를 모두 건너뛰었다. 결과는 `SUCCESS`다.
- `.164`의 기본·관리자 주소 `/api/admin/health`가 모두 HTTP 200, `deployment_color=green`을 반환했다.
- E2E 상품 ID `999946`과 주문 ID `10`(1,990원, pending)이 User API와 Admin 목록에 나타났다. 최초 E2E 집계는 상품 21건·주문 2건이었다.
- 후속 확인에서 다른 주문 ID `11`(198,000원)이 추가된 상태를 확인했다. 현재 화면은 상품 21건·주문 3건, 방송 7건·채팅 62건·좋아요 2건, Kafka 지연 757ms다.
- AC-01(같은 SHA 후속 빌드 생략): 완료. AC-02(실패 빌드 재시도): 완료 기록을 성공 검증 뒤에만 남기는 흐름을 확인했으며 실패 주입은 하지 않았다.

## 리뷰 · 보완 내역
- 가장 최근 성공 Admin SHA만 비교하므로 태그 없는 후속 빌드가 있어도 같은 커밋 중복 배포를 막는다.
- 실패한 배포는 완료 SHA를 기록하지 않아 다음 Admin 이벤트가 재시도할 수 있다.

## 남은 과제 · 공유 사항
- 실패 경로는 실제 서버에서 강제하지 않았다. 정상 배포 및 중복 이벤트 생략은 Jenkins에서 확인했다.