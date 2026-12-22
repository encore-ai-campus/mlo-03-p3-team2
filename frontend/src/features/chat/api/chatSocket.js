export function connectChat(broadcastKey, { onStatus, onMessage }) {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
  const path = '/api/live/broadcasts/' + encodeURIComponent(broadcastKey) + '/chat';
  let socket;
  let retry;
  let delay = 1000;
  let canSend = false;

  function readToken() {
    try {
      const session = JSON.parse(sessionStorage.getItem('enshora.auth'));
      return session?.expires_at > Date.now() ? session.access_token : null;
    } catch {
      return null;
    }
  }

  function open(accessToken = readToken()) {
    onStatus('채팅 연결 중…', false);
    const connection = new WebSocket(protocol + '//' + location.host + path);
    socket = connection;
    connection.onopen = () => connection.send(JSON.stringify({ access_token: accessToken }));
    connection.onmessage = ({ data }) => {
      if (socket !== connection) return;
      const event = JSON.parse(data);
      if (event.type === 'ready') {
        delay = 1000;
        canSend = event.can_send;
        onStatus(canSend ? '채팅을 입력해주세요' : '로그인 후 채팅할 수 있어요', canSend);
      } else if (event.type === 'message') {
        onMessage(event);
      }
    };
    connection.onclose = ({ code }) => {
      if (socket !== connection) return;
      canSend = false;
      if (code === 4401 && accessToken) {
        open(null);
      } else if (code === 1008) {
        onStatus('이 방송의 채팅을 사용할 수 없어요', false);
      } else {
        onStatus('채팅 다시 연결 중…', false);
        retry = setTimeout(open, delay);
        delay = Math.min(delay * 2, 10000);
      }
    };
  }

  function close() {
    clearTimeout(retry);
    const connection = socket;
    socket = undefined;
    canSend = false;
    connection?.close();
  }

  function syncSession(event) {
    if (event.key === 'enshora.auth' || event.key === null) {
      close();
      open();
    }
  }

  window.addEventListener('storage', syncSession);
  open();
  return {
    send(body) {
      if (!canSend || socket?.readyState !== WebSocket.OPEN) return false;
      socket.send(JSON.stringify({ body }));
      return true;
    },
    close() {
      close();
      window.removeEventListener('storage', syncSession);
    },
  };
}
