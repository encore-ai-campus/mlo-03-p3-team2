# 개발 PC에서 WebRTC 송출 테스트

개발 PC의 Chrome에서 카메라와 마이크를 열고, 같은 PC의 다른 탭에서
`/live/1`을 시청합니다. 영상·음성은 브라우저 간 WebRTC로 흐르고, FastAPI는
SDP와 ICE 메시지를 중계합니다.

## 방송별 스튜디오 테스트

1. `https://enshora.kro.kr/studio`에서 목업 LIVE 방송(101~114)을 고릅니다.
   `/studio/{id}`에서 **송출 시작**을 누르고 카메라·마이크 사용을 허용합니다.
   로컬에서는 `/api` Vite 프록시와 `localhost`를 사용합니다.
2. 다른 브라우저에서 같은 방송의 `/live/{id}`를 열어 재생을 확인합니다.
   **소리 켜기**로 음성을 확인할 수 있습니다. **송출 종료** 후에는 방송 이미지와
   **방송 종료** 상태가 표시됩니다.
3. 별도 기기에서 다른 방송을 송출하고 각각의 시청 화면을 엽니다. 한 방송을 종료해도
   다른 방송의 재생이 계속되는지 확인합니다.

스튜디오 미리보기와 시청 플레이어는 가로 영상의 가운데를 기준으로 세로 화면을 채웁니다.
가로 영상의 양옆은 화면에서 잘리므로 진행자와 상품은 미리보기 안에 맞춥니다.

목업 LIVE 방송은 로그인과 키 없이 송출하거나 시청할 수 있습니다.
`/api/live/broadcasts/{broadcast_id}/signaling`은 Origin을 검사하고 1 이상의 정수 ID를
받습니다. 서버는 방송의 존재 여부를 조회하지 않습니다. 방송마다 독립된 방에서 먼저
참가한 송출자 한 명이 송출하며, 송출자와 시청자가 모두 나가면 방이 정리됩니다.
송출자와 시청자 기기 사이에는 WebRTC 연결이 가능해야 합니다.

## HAProxy를 거쳐 배포된 FastAPI에 연결

1. 블루·그린 전환 전에 양쪽 FastAPI VM의 `/srv/fastapi/.env`에 같은 32자 이상의
   별도 무작위 `LIVE_PUBLISHER_KEY`를 설정합니다. `CORS_ALLOWED_ORIGINS`에
   기존 주소를 유지하면서 `http://localhost:5173`과 `https://enshora.kro.kr`을 포함합니다.
   그다음 승인된 배포 절차로 시그널링 API와 시청 화면을 반영합니다. 시그널링 상태는
   단일 Uvicorn 워커에 있으므로 슬롯이 바뀌면 시청 페이지를 새로고침하고 송출을 다시
   시작합니다.
2. 개발 PC의 `frontend/.env.local`에 아래 값을 넣고 `npm run dev`를 실행합니다.
   인증서는 HAProxy에 둡니다. 송출 키는 FastAPI 환경과 개발용 페이지의 입력란에서만 사용합니다.

   ```dotenv
   VITE_API_BASE_URL=https://enshora.kro.kr/api
   ```

3. Chrome에서 `http://localhost:5173/dev-broadcast`를 열고 송출 키를 입력해
   **송출 시작**을 누릅니다. 카메라 미리보기와 **송출 중** 상태를 확인합니다.
4. 새 탭에서 `http://localhost:5173/live/1`을 열면 자동으로 연결합니다.
   브라우저 기본 플레이어로 재생·일시정지와 음량을 조절합니다. 브라우저가 소리 자동 재생을
   차단하면 음소거로 재생하므로, 플레이어의 음소거를 해제해 음성을 확인합니다.
5. 시청 탭 하나를 방송 목록으로 이동시키고 다른 시청 탭은 닫습니다. 송출 화면의 시청 연결
   수가 각각 하나씩 줄어드는지 확인합니다. 시청 페이지로 돌아오면 다시 자동으로 연결합니다.

개발자 도구의 **Network → WS**에서
`wss://enshora.kro.kr/api/live/broadcasts/market/signaling`의 `101` 응답을 확인할 수 있습니다.
기존 배포처럼 HAProxy의 `/api/` 요청이 FastAPI로 직접 가면 해당 경로가 API 슬롯으로 전달됩니다.
`403`이면 백엔드 릴리스에 경로가 포함되어 있는지, 송출 키 설정과 Origin이 맞는지 확인합니다.
`101` 이후 영상 연결이 실패하면 `chrome://webrtc-internals`에서 ICE 연결을 확인합니다.
같은 LAN 밖의 시청자와 테스트할 경우 접근 가능한 HTTPS 프론트 주소와
`VITE_WEBRTC_STUN_URL`을 사용하세요. 네트워크가 직접 연결을 막으면 STUN만으로 연결되지
않을 수 있습니다. 시청자 수를 늘릴 때는 송출 PC의 업로드와 수신 FPS, 패킷 손실을 함께 봅니다.

로컬 FastAPI로만 검증할 때는 백엔드를 `uvicorn app.main:app --port 8000`으로 실행하고
프론트는 `VITE_API_BASE_URL=/api`를 사용합니다. Vite가 WebSocket을 로컬 백엔드로 전달합니다.

## 시그널링 메시지

`WS /api/live/broadcasts/market/signaling`의 첫 JSON 메시지는
`{"role":"viewer"}` 또는 `{"role":"publisher","publisher_key":"…"}`입니다.
숫자 ID 경로에서는 송출자가 `{"role":"publisher"}`로 참가합니다.
방마다 송출자는 최대 한 명입니다. 서버는 송출자에게 시청자의 `viewer_joined`와 `viewer_left`를
보내고, 시청자에게는 송출을 기다리는 `waiting`과 송출 종료를 알리는 `broadcast_ended`를
보냅니다. SDP와 ICE는 `type`에 `offer`, `answer`, `candidate` 중 하나를 넣고
시청자의 `peer_id`와 브라우저가 생성한 `payload` 객체를 함께 보냅니다.
새 송출을 시작하면 대기 중인 시청자와 새 WebRTC 연결을 협상합니다.
