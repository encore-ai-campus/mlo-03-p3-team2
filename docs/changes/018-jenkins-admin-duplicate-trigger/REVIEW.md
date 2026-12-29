# Admin Jenkins 중복 배포 이벤트 방지 — REVIEW

- 관련 PLAN: [PLAN.md](PLAN.md) | PR: #199

## 검증 결과
- `git diff --check`: 통과
- Jenkins #95(main 푸시)와 #96(GitHub Actions 태그 푸시)이 같은 SHA `5e5b656a192734dfac6e8339cfc929dee1bcf0`를 배포한 원인을 확인했다.
- 사전 E2E: User API 상품·주문이 Admin Kafka 조회본과 화면 집계(상품 21건, 주문 2건)에 반영됐다.
- AC-01(같은 SHA 두 번째 Jenkins 실행 생략): PR 병합 뒤 Jenkins 빌드로 확인 예정.
- AC-02(실패한 배포는 재시도 가능): Jenkins 배포 실패 시 완료 SHA 설명이 기록되지 않는 코드 흐름을 확인했다.

## 리뷰 · 보완 내역
- 비관리자 라벨 빌드는 기존처럼 Admin 배포를 건너뛴다.
- 같은 커밋의 마지막 성공 Admin SHA를 Jenkins 빌드 설명에서 찾아 중복 실행을 판별한다.

## 남은 과제 · 공유 사항
- PR 병합 후 Jenkins 첫 배포 및 같은 SHA 후속 빌드의 전환 생략을 확인하고 이 문서를 갱신한다.
