# Admin Jenkins 중복 배포 이벤트 방지 — PLAN

## 범위
- 위험도: R3 (Jenkins 배포 흐름과 HAProxy 전환)
- 상태: 구현·배포 검증 완료
- 담당: Admin·인프라
- 동일 main 커밋에 대해 GitHub main 푸시와 배포 태그 푸시가 각각 Admin Jenkins를 실행하는 문제를 막는다.
- PR #196 병합 커밋 `5e5b656a192734dfac6e8339cfc929dee1bcf0`에서 #95와 #96이 각각 시작됐다.
- #95는 `naturedevworks`의 main 푸시, #96은 `github-actions[bot]`의 태그 푸시였다. 둘 다 같은 커밋과 `admin` 태그를 처리했다.
- `disableConcurrentBuilds()`는 두 실행을 순서대로 처리하지만 두 번째 실행을 중복으로 판단하지 못한다.

## 변경 계획
- Admin Jenkinsfile이 현재 체크아웃한 커밋 SHA를 확인한다.
- HAProxy 검증까지 성공한 빌드만 해당 SHA를 Jenkins 빌드 설명에 기록한다.
- 다음 Admin 빌드는 과거 성공 Admin 빌드 설명에서 가장 최근 완료 SHA를 찾아 현재 SHA와 같으면 패키징·SSH 배포·HAProxy 전환을 건너뛴다.
- 앞선 배포가 실패했거나 태그 없는 빌드이면 재시도를 막지 않는다.
- 인프라 Jenkins 안내 문서에 중복 이벤트 처리와 검증 결과를 기록한다.

## 호환성·복구
- DB, API, Kafka 토픽, consumer group 및 이벤트 형식은 변경하지 않는다.
- Blue/Green 배포와 현재 서비스 데이터에는 스키마 영향이 없다.
- Jenkinsfile 변경을 되돌리면 기존 동작으로 복구할 수 있다. 실패한 배포는 SHA 완료 기록을 남기지 않아 다음 빌드가 재시도한다.

## 검증
- Jenkinsfile 변경의 공백·diff 검사를 통과한다.
- `admin` 라벨 병합 이벤트 뒤 첫 Jenkins 빌드는 배포하고, 같은 SHA의 후속 이벤트는 전환 없이 건너뛰는지 확인한다.
- 최종 `/api/admin/health` 색상과 Admin 대시보드 응답을 확인한다.
