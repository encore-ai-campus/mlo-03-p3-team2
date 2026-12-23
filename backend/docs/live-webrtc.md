# 개발 PC에서 WebRTC 송출 테스트

개발 PC의 Chrome에서 카메라와 마이크를 열고, 같은 PC의 다른 탭에서
`/live/{id}`를 시청합니다. 영상·음성은 브라우저 간 WebRTC로 흐르고, FastAPI는
SDP와 ICE 메시지를 중계합니다.

## 방송별 스튜디오 테스트

1. `https://admin.enshora.kro.kr/studio`에 관리자로 로그인합니다. 방송 제목을 입력하고
   **송출 시작**을 누른 뒤 카메라·마이크 사용을 허용합니다.
   로컬에서는 [프론트 README](../../frontend/README.md#관리자-인증)의 관리자 화면 설정을 사용합니다.
2. 다른 브라우저에서 같은 방송의 `/live/{id}`를 열어 재생을 확인합니다.
   **소리 켜기**로 음성을 확인할 수 있습니다. **송출 종료** 후에는 방송 이미지와
   **방송 종료** 상태가 표시됩니다.
3. 별도 기기에서 다른 방송을 송출하고 각각의 시청 화면을 엽니다. 한 방송을 종료해도
   다른 방송의 재생이 계속되는지 확인합니다.

스튜디오 미리보기와 시청 플레이어는 가로 영상의 가운데를 기준으로 세로 화면을 채웁니다.
가로 영상의 양옆은 화면에서 잘리므로 진행자와 상품은 미리보기 안에 맞춥니다.

송출을 시작하면 `POST /api/live/broadcasts`가 관리자 권한을 확인하고 방송 번호와
`publisher_key`를 발급합니다. 이 키로 `/api/live/broadcasts/{broadcast_id}/signaling`에 접속한
송출자 한 명만 송출할 수 있고, 시청에는 로그인이 필요 없습니다. 접속이 끊기면 방송이 삭제됩니다.

`GET /api/live/broadcasts`는 송출 중인 방송을 최근 순서로 반환하고, 메인 화면은 10초마다 조회합니다.
방송은 FastAPI 메모리에만 있습니다. 번호는 1부터 커지고 서버를 재시작하면 다시 1부터입니다.
목업 방송이 쓰는 101~499는 건너뜁니다. 배포로 슬롯이 바뀌면 송출을 다시 시작해야 합니다.

메인의 미리보기(배너 맨 앞 카드, 마우스를 올린 카드)도 송출 PC에서 영상을 직접 받습니다.
시청자 수에는 넣지 않지만 송출 PC의 업로드는 그만큼 늘어납니다.

송출자와 시청자 기기 사이에는 WebRTC 연결이 가능해야 합니다.

## HAProxy를 거쳐 배포된 FastAPI에 연결

1. 양쪽 FastAPI의 `CORS_ALLOWED_ORIGINS`에 `http://localhost:5173`과
   `http://admin.localhost:5173`이 포함되어 있는지 확인합니다.
   시그널링 상태는 단일 Uvicorn 워커에 있으므로 슬롯이 바뀌면 시청 페이지를 새로고침하고
   송출을 다시 시작합니다.
2. 개발 PC의 `frontend/.env.local`에 아래 값을 넣고 `npm run dev`를 실행합니다.
   이 값은 영상 시그널링에만 적용되며 채팅·로그인·상품 조회는 Vite 프록시를 사용합니다.

   ```dotenv
   VITE_API_BASE_URL=https://enshora.kro.kr/api
   ```

3. `http://admin.localhost:5173/studio`에서 송출하고, 표시되는 시청 화면 링크에서 재생을
   확인합니다. 운영 서버에 직접 연결되므로 방송이 운영 메인 화면에도 표시됩니다.

개발자 도구의 **Network → WS**에서
`wss://enshora.kro.kr/api/live/broadcasts/{id}/signaling`의 `101` 응답을 확인할 수 있습니다.
기존 배포처럼 HAProxy의 `/api/` 요청이 FastAPI로 직접 가면 해당 경로가 API 슬롯으로 전달됩니다.
`403`이면 백엔드 릴리스에 경로가 포함되어 있는지, Origin이 맞는지 확인합니다.
`101` 이후 영상 연결이 실패하면 `chrome://webrtc-internals`에서 ICE 연결을 확인합니다.
같은 LAN 밖의 시청자와 테스트할 경우 접근 가능한 HTTPS 프론트 주소와
`VITE_WEBRTC_STUN_URL`을 사용하세요. 네트워크가 직접 연결을 막으면 STUN만으로 연결되지
않을 수 있습니다. 시청자 수를 늘릴 때는 송출 PC의 업로드와 수신 FPS, 패킷 손실을 함께 봅니다.

로컬 FastAPI로만 검증할 때는 백엔드를 `uvicorn app.main:app --port 8000`으로 실행하고
프론트는 `VITE_API_BASE_URL=/api`를 사용합니다. Vite가 WebSocket을 로컬 백엔드로 전달합니다.

## 시그널링 메시지

`WS /api/live/broadcasts/market/signaling`의 첫 JSON 메시지는
`{"role":"viewer"}` 또는 `{"role":"publisher","publisher_key":"…"}`입니다.
이 경로를 사용하는 화면은 현재 없습니다.
숫자 ID 경로에서는 방송을 만들 때 받은 `publisher_key`로 참가합니다.
방마다 송출자는 최대 한 명입니다. 서버는 송출자에게 시청자의 `viewer_joined`와 `viewer_left`를
보내고, 시청자에게는 송출을 기다리는 `waiting`과 송출 종료를 알리는 `broadcast_ended`를
보냅니다. SDP와 ICE는 `type`에 `offer`, `answer`, `candidate` 중 하나를 넣고
시청자의 `peer_id`와 브라우저가 생성한 `payload` 객체를 함께 보냅니다.
새 송출을 시작하면 대기 중인 시청자와 새 WebRTC 연결을 협상합니다.
