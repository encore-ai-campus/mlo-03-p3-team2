import { webSocketUrl } from '../../../shared/api.js'
import { isSessionKey, readSession } from '../../auth/data/session.js'

const MIN_RETRY_MS = 1000
const MAX_RETRY_MS = 10000
const CLOSE_INVALID_TOKEN = 4401
const CLOSE_NOT_ALLOWED = 1008

// 관리자 토큰은 회원 채팅에 쓸 수 없으므로 관리자 화면은 isReadOnly로 토큰 없이 접속한다.
// 이 접속은 시청자 수에서 뺀다.
export function connectChat(
  broadcastKey,
  {
    onStatus, onMessage, onNotice = () => {}, onProducts = () => {}, onEnded = () => {},
    onReady = () => {}, onDisconnect = () => {}, onViewers = () => {}, onLikes = () => {},
  },
  { isReadOnly = false } = {},
) {
  const url = webSocketUrl(`/live/broadcasts/${encodeURIComponent(broadcastKey)}/chat`)
  let socket
  let retry
  let delay = MIN_RETRY_MS
  let canSend = false

  function open(accessToken = isReadOnly ? null : readSession()?.access_token ?? null) {
    onStatus('채팅 연결 중…', false)
    const connection = new WebSocket(url)
    socket = connection
    connection.onopen = () => connection.send(JSON.stringify({
      access_token: accessToken, is_viewer: !isReadOnly,
    }))
    connection.onmessage = ({ data }) => {
      if (socket !== connection) return
      const event = JSON.parse(data)
      if (event.type === 'ready') {
        delay = MIN_RETRY_MS
        canSend = event.can_send
        onStatus(canSend ? '채팅을 입력해주세요' : '로그인 후 채팅할 수 있어요', canSend)
        onNotice(event.notice)
        onReady()
        onLikes({ type: 'ready', like_count: event.like_count })
      } else if (event.type === 'message') {
        onMessage(event)
      } else if (event.type === 'notice') {
        onNotice(event.body)
      } else if (event.type === 'products' && Array.isArray(event.products)) {
        onProducts(event.products)
      } else if (event.type === 'viewers') {
        onViewers(event.count)
      } else if (event.type === 'like') {
        onLikes(event)
      } else if (event.type === 'ended') {
        onEnded()
      }
    }
    connection.onclose = ({ code }) => {
      if (socket !== connection) return
      canSend = false
      onDisconnect()
      if (code === CLOSE_INVALID_TOKEN && accessToken) {
        open(null)
      } else if (code === CLOSE_NOT_ALLOWED) {
        onStatus('이 방송의 채팅을 사용할 수 없어요', false)
      } else {
        onStatus('채팅 다시 연결 중…', false)
        retry = setTimeout(open, delay)
        delay = Math.min(delay * 2, MAX_RETRY_MS)
      }
    }
  }

  function disconnect() {
    clearTimeout(retry)
    const connection = socket
    socket = undefined
    canSend = false
    connection?.close()
  }

  function syncSession({ key }) {
    if (!isSessionKey(key)) return
    disconnect()
    open()
  }

  window.addEventListener('storage', syncSession)
  open()
  return {
    send(body) {
      if (!canSend || socket?.readyState !== WebSocket.OPEN) return false
      socket.send(JSON.stringify({ body }))
      return true
    },
    close() {
      disconnect()
      window.removeEventListener('storage', syncSession)
    },
  }
}
