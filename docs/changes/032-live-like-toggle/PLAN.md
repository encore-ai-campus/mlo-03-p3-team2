# 032 — 라이브 좋아요 등록·취소 전환 계획

- 등급: R3 (운영 데이터 정리는 R4로 별도 승인) | 담당: 이세훈 | 상태: [운영 배포·확인 완료](REVIEW.md)
- 관련 작업: [#236](https://github.com/encore-ai-campus/mlo-03-p3-team2/issues/236), [PR 240 화면 변경](https://github.com/encore-ai-campus/mlo-03-p3-team2/pull/240)
- 공유 대상: 이자연(화면·관리자 집계), 조경호(부하 재측정)

## 목적
- 화면은 계정당 좋아요 1개를 등록·취소하는데, 서버는 누를 때마다 횟수를 더하고 상태 조회 API가 없다.
- 서버를 화면 계약에 맞춘다. DB 구조, 프론트, Admin 코드는 바꾸지 않는다.

## API 계약 (`/api/live/broadcasts/{route_key}/likes`)
| 요청 | 인증 | 동작 | 응답 |
| --- | --- | --- | --- |
| `GET` | 선택 | 비로그인은 `is_liked=false`, 잘못된 토큰은 401 | `{is_liked, like_count}` |
| `POST` | 필수 | 내 행이 없으면 등록, 있으면 취소 | `{is_liked, like_count}` |

- `like_count`는 좋아요한 계정 수다. 방송 상세의 `like_count`도 같은 기준을 쓴다.
- 계정별 응답이므로 `GET`에 `Cache-Control: private, no-store`를 붙인다.

## 구현 (`backend/live/`)
- `broadcast/repository.py`: 개수는 `COUNT(*)`로 센다. `ON DUPLICATE KEY UPDATE tap_count + 1`로 등록하고, 2 이상이 된 행(이미 누름)은 같은 트랜잭션에서 `DELETE`한다.
  - 삭제를 먼저 하면 여러 계정의 동시 첫 좋아요가, `INSERT IGNORE`를 쓰면 한 계정의 동시 연타가 교착된다(임시 MariaDB에서 확인).
- `broadcast/router.py`·`schemas.py`: `GET`과 `is_liked`를 추가한다.
- `auth/dependencies.py`: 토큰이 없으면 `None`을 주는 선택 로그인을 추가한다.
- `tests/`: 등록→취소→재등록, 두 계정의 개수, 비로그인·잘못된 토큰 조회, 읽기 전용 모드를 확인한다.
- `tests/load/admin_e2e_latency.py`: 매번 +1이라는 가정을 등록·취소에 맞게 고친다.
- 구현 후 `SPEC.md`, `docs/kafka/live.md`·`admin.md`, 루트 `PLAN.md` 목록을 갱신한다.

## 데이터 호환성
- `tap_count`는 Admin 집계가 읽으므로 유지하며, 커밋된 새 행은 항상 1이다. 취소는 CDC 수정·삭제 이벤트로 나가고 Admin은 이미 이를 처리한다.
- 기존 누적 행도 방송 화면에서는 1명으로 센다. Admin은 `tap_count`를 더하므로 정리 전까지 더 크게 보인다.
- 배포 확인 뒤, 2 이상인 행 수를 조회·백업하고 별도 승인을 받아 `tap_count`를 1로 맞춘다(R4).

## 검증과 롤백
- 로컬: AGENTS.md 5장의 백엔드 검증 명령
- 운영: 등록·취소·새로고침 후 화면 유지, Admin 수치 증감, 여러 계정 동시 요청의 응답 시간과 교착 여부(#236 재측정)
- 롤백: 이전 Live 릴리스로 되돌린다. 구조 변경이 없어 DB 복구는 필요 없다. 취소로 지워진 행은 돌아오지 않는다.
