# 라이브 홈쇼핑 무중단 배포 가이드

이 문서는 Enshora 라이브 홈쇼핑의 블루-그린 무중단 배포 구조와 WebSocket/WebRTC 장기 연결 환경에서의 운영 원칙·단계별 개선 기준을 정리합니다. 기본 Jenkins 파이프라인 및 HAProxy 설정은 [common-blue-green-deploy.md](common-blue-green-deploy.md)를 따릅니다.

## 1. 현재 블루-그린 배포 구조

1. **환경변수 주입 (`.env`)**
   - Jenkins `mlo-02` 폴더의 `Secret file` 자격증명(`enshora-backend-env`)을 단일 원본으로 사용합니다.
   - `infra/jenkins/vars/productionDeploy.groovy`의 `prepareBackendEnv()`가 HAProxy 전환 전에 필수 키 7개(`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `AUTH_SECRET_KEY`, `ADMIN_SIGNUP_KEY`)의 누락·빈 값을 Fail-Fast로 검사합니다.
   - `infra/jenkins/backend/node.sh`가 전송된 `.env`를 `umask 077`로 릴리스 폴더에 배치하고, 노드별 유일한 차이 값인 `DEPLOYMENT_COLOR`만 `blue` 또는 `green`으로 덮어씁니다.
   - 배포에 사용한 Jenkins 작업 공간(`.deploy-work/.env`)과 원격 임시 디렉터리의 `.env`는 종료 시 즉시 삭제합니다.
2. **트래픽 전환 및 양 슬롯 동기화**
   - `productionDeploy.groovy`의 `deployDomain('backend')`는 `prepare(대기 준비) → install(대기 배포) → switch(트래픽 전환) → prepare(이전 운영 준비) → install(이전 운영 동기화)` 순서로 실행합니다.
   - `infra/jenkins/proxy.sh`는 `/run/haproxy/admin.sock`과 `/etc/haproxy/deploy-maps/backend.map`을 통해 신규 요청을 새 슬롯으로 전환하고, `/api/health`의 `deployment_color`가 대상 색상과 일치하는지 검증합니다.

## 2. REST API와 라이브(WebSocket/WebRTC)의 차이

| 구분 | 현재 무중단 여부 | 동작 특성 |
|---|---|---|
| REST API (상품·인증·조회) | **신규 요청 무중단** | 요청 단위가 짧아 HAProxy `map` 전환 즉시 신규 요청은 새 슬롯으로 이동합니다. 구 슬롯의 진행 중 요청은 `wait_idle` 대기 후 재시작되므로 대기 시간을 넘는 장기 요청은 중단될 수 있습니다. |
| 라이브 시그널링 (WebSocket) | **부분 무중단** | `backend/app/live/signaling_router.py`의 `/api/live/broadcasts/market/signaling`, `/api/live/broadcasts/103/signaling`은 장기 TCP 연결을 유지합니다. |

- **장기 연결 처리 (`wait_idle`)**: `infra/jenkins/proxy.sh`의 `wait_idle()`은 대기 슬롯의 활성 세션(`scur`)과 대기 요청(`qcur`)이 `0 0`이 될 때까지 15회 × 2초 간격(누적 대기 30초 + HAProxy 상태 조회 시간)으로 기다립니다. 그 이후에도 장기 연결이 남아 있으면 `($state)` 경고를 남기고 다음 단계(`node.sh`의 `systemctl restart enshora-backend.service`)로 진행해 배포가 무한 대기하지 않도록 합니다.
- **전환 직후 영향**: 구 슬롯을 동기화하기 위해 서비스를 재시작하면 구 슬롯에 붙어 있던 WebSocket 연결은 끊깁니다. 현재 `frontend/src/features/live/api/signaling.js`의 `connectSignaling()`은 `onclose`를 호출자에게 전달할 뿐 자동 재연결(backoff + jitter)은 내장하고 있지 않습니다.
- **인메모리 시그널링 상태**: 현재 `app.state.market_signaling`과 `app.state.studio_signaling`은 각 FastAPI 프로세스 메모리에 저장됩니다. 따라서 Blue와 Green에 클라이언트가 나뉘어 연결된 과도기에는 서로 다른 프로세스 메모리를 바라보게 됩니다.

## 3. 운영 환경변수 체크리스트 (`enshora-backend-env`)

`backend/app/core/config.py` 기준으로 Blue와 Green은 아래 원칙을 지켜야 합니다.

- **양 슬롯 동일 유지 필수**: `DB_*`, `AUTH_SECRET_KEY`(32자 이상, 다르면 전환 시 JWT 인증 실패), `ADMIN_SIGNUP_KEY`(사용 시 32자 이상)
- **운영 시 누락 여부 확인 필요**:
  - `CORS_ALLOWED_ORIGINS`: 미설정 시 `http://localhost:5173`, `http://127.0.0.1:5173` 기본값 사용
  - `LIVE_PUBLISHER_KEY`: 마켓 방송 송출 키(사용 시 32자 이상)
  - `LIVE_PRODUCT_IMAGE_DIR`: 상품 이미지 디렉터리(사용 시 Blue·Green 양쪽 서버에 동일 경로와 파일 필요)
- **운영 `.env`에서 제외 권장**:
  - `DEPLOYMENT_COLOR`: `node.sh`가 서버별로 자동 설정
  - `DATABASE_URL`: `config.py`에서 `DB_*`보다 우선하므로 `DB_*` 방식 사용 시 키 자체를 생략

## 4. 라이브 홈쇼핑 무중단 운영 원칙 및 단계별 개선

오버엔지니어링을 피하고 프로젝트 규모에 맞춰 아래 순서로 운영·개선합니다.

1. **운영 원칙 (현재 적용)**
   - **생방송 중 백엔드 배포 자제**: 불가피하게 배포해야 하면 시청자·송출자 연결이 적은 시점에 진행합니다.
   - **단일 크리덴셜 관리**: 환경변수 변경은 반드시 Jenkins `mlo-02` 폴더의 `enshora-backend-env` 한 곳에서만 수정합니다.
2. **1단계 개선 (프론트 자동 재연결)**
   - `frontend/src/features/live/api/signaling.js` 또는 호출부에 랜덤 지연(Jitter, 예: 0.5~3초) 기반 WebSocket 자동 재연결을 추가해, 구 슬롯 재시작 시 시청자가 새로고침 없이 새 슬롯으로 복구되도록 합니다.
   - 현재 `LiveVideoPlayer.vue`, `studioViewer.js`, `DevBroadcastView.vue`는 시그널링이 끊기면 WebRTC peer 연결도 함께 닫도록 구현되어 있습니다. 따라서 끊김 없는 복구를 위해서는 재연결 시 시그널링 재협상을 자동으로 다시 수행하거나, 일시 단절 동안 peer 종료를 유예하는 처리가 함께 필요합니다.
3. **2단계 개선 (채팅 도메인 연동 시 상태 공유)**
   - 생방송 채팅과 시그널링이 전환 과도기에도 분리되지 않도록 Redis Pub/Sub을 백플레인으로 연동합니다.
4. **3단계 개선 (필요 시 구 슬롯 동기화 분리)**
   - 생방송 중 상시 무중단 배포가 반드시 필요해지면, 트래픽 전환(`switch`)까지만 자동 실행하고 구 슬롯 동기화는 방송 종료 후 별도 실행하는 구조로 분리합니다.
