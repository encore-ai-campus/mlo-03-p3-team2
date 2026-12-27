# 라이브 홈쇼핑 무중단 배포 가이드

이 문서는 Enshora 라이브 홈쇼핑의 블루-그린 무중단 배포 구조와 WebSocket/WebRTC 장기 연결 환경에서의 운영 원칙·단계별 개선 기준을 정리합니다. 기본 Jenkins 파이프라인 및 HAProxy 설정은 [infra/jenkins/README.md](../infra/jenkins/README.md)를 따릅니다.

## 1. 현재 블루-그린 배포 구조 (`v2`)

1. **환경변수 주입 (`.env`)**
   - Jenkins `mlo-02` 폴더의 `Secret file` 자격증명(`enshora-backend-env`)을 단일 원본으로 사용합니다.
   - [infra/jenkins/backend/Jenkinsfile](../infra/jenkins/backend/Jenkinsfile)이 배포 전 필수 키 6개(`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `AUTH_SECRET_KEY`)의 누락·빈 값을 Fail-Fast로 검사합니다.
   - 배포 대상 서버에 전송된 `.env`를 `umask 077`로 `${APP_ROOT}/releases/.../${SERVICE_DIR}/.env`에 배치하고, 노드별 차이 값인 `DEPLOYMENT_COLOR`만 `blue` 또는 `green`으로 덮어씁니다.
   - 배포에 사용한 Jenkins 작업 공간(`.env`, `release.tar`)과 원격 임시 디렉터리의 파일은 종료 시 즉시 삭제합니다.
2. **서비스 배치 및 트래픽 전환**
   - 현재 Jenkins 파이프라인은 `user`(`:8000`) 서비스를 FastAPI Blue/Green 슬롯(`.167`/`.168`) 중 비활성 슬롯에 배포한 뒤 [infra/jenkins/switch.sh](../infra/jenkins/switch.sh)로 `/run/haproxy/admin.sock`과 `/etc/haproxy/deploy-maps/backend.map`을 갱신해 트래픽을 전환합니다(구 슬롯 자동 동기화는 수행하지 않음).
   - 향후 `admin`(`:8100`)·`video`(`:8200`)는 같은 FastAPI 서버에 서비스별 독립 `.venv`(`APP_ROOT`)로 확장하고, `live`(`:8000`)는 HAProxy 서버(`.164`, 실물 `.163`)에 단독 배포해 일반 API 배포 영향을 분리합니다.

## 2. REST API와 라이브(WebSocket/WebRTC)의 차이

| 구분 | 무중단 특성 | 동작 특성 |
|---|---|---|
| REST API (상품·인증·조회) | **신규 요청 무중단** | 요청 단위가 짧아 HAProxy `map` 전환 즉시 신규 요청이 새 슬롯으로 이동합니다. |
| 라이브 시그널링 (WebSocket, `live` 서비스 구현 예정) | **부분 무중단** | 장기 TCP 연결을 유지하므로 프로세스 재시작 시 기존 연결이 끊깁니다. 별도 서버(`:8000`)로 분리해 일반 API 배포와 영향을 격리합니다. |

- 프론트엔드 시그널링 클라이언트(`frontend/src/features/live/api/signaling.js`)는 `onclose`를 호출자에게 전달할 뿐 자동 재연결(backoff + jitter)은 내장하고 있지 않으며, `frontend/src/features/live/hooks/useStudioStream.js`에서 연결 종료를 처리합니다.

## 3. 운영 환경변수 체크리스트 (`enshora-backend-env`)

[backend/user/config.py](../backend/user/config.py) 기준으로 Blue와 Green은 아래 원칙을 지켜야 합니다.

- **양 슬롯 동일 유지 필수**: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `AUTH_SECRET_KEY`(32자 이상, 다르면 전환 시 JWT 인증 실패)
- **운영 시 누락 여부 확인 필요**:
  - `CORS_ALLOWED_ORIGINS`: 미설정 시 `http://localhost:5173`, `http://127.0.0.1:5173` 기본값 사용
- **운영 `.env`에서 제외 권장**:
  - `DEPLOYMENT_COLOR`: `Jenkinsfile`이 대상 슬롯(`blue`/`green`)에 맞게 자동 덮어씀
  - `DATABASE_URL`: `config.py`에서 `DB_*`보다 우선하므로 `DB_*` 방식 사용 시 키 자체를 생략

## 4. 라이브 홈쇼핑 무중단 운영 원칙 및 단계별 개선

1. **운영 원칙 (현재 적용)**
   - **생방송 중 배포 자제**: 불가피하게 배포해야 하면 시청자·송출자 연결이 적은 시점에 진행합니다.
   - **단일 크리덴셜 관리**: 환경변수 변경은 반드시 Jenkins `mlo-02` 폴더의 `enshora-backend-env` 한 곳에서만 수정합니다.
2. **1단계 개선 (`live` 서비스 구현 시 프론트 자동 재연결)**
   - `frontend/src/features/live/api/signaling.js` 또는 `useStudioStream.js`에 랜덤 지연(Jitter, 예: 0.5~3초) 기반 WebSocket 자동 재연결을 추가해, 서버 재시작 시 시청자가 새로고침 없이 복구되도록 합니다.
3. **2단계 개선 (다중 인스턴스 상태 공유)**
   - 향후 `live` 서비스도 다중 인스턴스로 확장할 경우 Redis Pub/Sub 등으로 시그널링·채팅 상태를 공유합니다.
