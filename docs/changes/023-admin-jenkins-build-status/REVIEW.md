# Admin Jenkins 빌드 표시 — REVIEW

- 관련 PLAN: [PLAN.md](PLAN.md) | PR: [#228](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/228)

## 검증 결과
- `git diff --check`: 통과
- Groovy 문법 검사: 통과 (Jenkins Declarative 문법 검사는 로그인이 필요해 미실행)
- `Check Label`과 `post` 블록 모의 실행: 12건 통과
  - admin 태그가 있는 머지·스쿼시 커밋(PR 225·222·199)은 PR 번호와 제목을 표시한다.
  - admin 태그가 없는 커밋(PR 224·207·200)과 직접 푸시는 기본 빌드 번호를 유지한다.
  - 기존·새 설명 형식 모두에서 같은 커밋의 중복 배포를 건너뛴다.
  - 실패·중단 단계 표시에 `admin-deployed` 표식이 남지 않는다.

## 리뷰 · 보완 내역
- 배포 명령, HAProxy 전환, 단계 실행 조건은 변경하지 않았다.
- HAProxy 전환 뒤 검증에서 실패해도 `배포 실패: Verify HAProxy`로 표시된다. 이때 트래픽은 이미 전환된 상태일 수 있다.

## 남은 과제 · 공유 사항
- 병합 후 Jenkins 빌드 목록에서 실제 표시를 확인한다.
- `infra/`만 바뀐 PR은 admin 라벨이 자동으로 붙지 않아 `건너뜀: admin 라벨 없음`으로 표시된다. 배포까지 확인하려면 `admin` 라벨을 직접 붙인다.
