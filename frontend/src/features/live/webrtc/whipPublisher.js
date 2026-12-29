import { exchangeSdp } from './sdp.js'

const RETRY_MS = 2500
const CONNECT_LIMIT_MS = 10_000
const VERIFY_MS = 1500
// 갑자기 끊긴 이전 송출을 서버가 정리하는 데 30초 넘게 걸린다.
const REFUSED_LIMIT_MS = 45_000

// MediaMTX는 VP8 영상을 mp4로 녹화하지 못한다. 녹화본의 해상도도 바뀌지 않게 한다.
async function preferH264(transceiver) {
  const { codecs } = RTCRtpSender.getCapabilities('video')
  transceiver.setCodecPreferences(codecs.filter(({ mimeType }) => mimeType === 'video/H264'))
  const params = transceiver.sender.getParameters()
  params.degradationPreference = 'maintain-resolution'
  await transceiver.sender.setParameters(params)
}

// 상태: connecting(연결 중), live(송출 중), reconnecting(재연결 중),
//       waiting(이전 송출 정리 대기), occupied(다른 곳에서 송출 중, 재시도 안 함)
export function publishStream(routeKey, stream, onState) {
  const endpoint = `/media/${encodeURIComponent(routeKey)}/whip`
  const sessionUrls = new Set() // 서버에서 아직 지우지 못한 송출
  let peer
  let timer
  let attempt = 0
  let refusedAt = null
  let wasLive = false

  async function removeSession(url) {
    try {
      const { ok, status } = await fetch(url, { method: 'DELETE', keepalive: true })
      if (ok || status === 404) sessionUrls.delete(url)
    } catch {
      // 네트워크가 끊겼으면 다음 연결 전에 다시 지운다.
    }
  }

  function disconnect() {
    attempt += 1
    clearTimeout(timer)
    peer?.close()
    peer = undefined
  }

  function retry(state) {
    disconnect()
    onState(state ?? (wasLive ? 'reconnecting' : 'connecting'))
    timer = setTimeout(connect, RETRY_MS)
  }

  function handleRefused() {
    refusedAt ??= Date.now()
    if (Date.now() - refusedAt < REFUSED_LIMIT_MS) {
      retry('waiting')
    } else {
      stop()
      onState('occupied')
    }
  }

  // 같은 방송을 이미 송출 중이어도 연결은 잠시 성공하므로, 세션이 남아 있는지 확인한다.
  async function verify(url, isCurrent) {
    const response = await fetch(url, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/trickle-ice-sdpfrag', 'If-Match': '*' },
      body: '',
      signal: AbortSignal.timeout(CONNECT_LIMIT_MS),
    }).catch(() => null)
    if (!isCurrent()) return
    if (response?.status === 404) {
      sessionUrls.delete(url)
      handleRefused()
    } else if (response?.ok) {
      refusedAt = null
      wasLive = true
      onState('live')
    } else {
      retry()
    }
  }

  async function connect() {
    const current = ++attempt
    const isCurrent = () => current === attempt
    timer = setTimeout(retry, CONNECT_LIMIT_MS)
    await Promise.all([...sessionUrls].map(removeSession))
    if (!isCurrent()) return

    const connection = new RTCPeerConnection()
    peer = connection
    try {
      for (const track of stream.getTracks()) {
        const transceiver = connection.addTransceiver(track, { direction: 'sendonly', streams: [stream] })
        if (track.kind === 'video') await preferH264(transceiver)
      }
      const location = await exchangeSdp(connection, endpoint)
      sessionUrls.add(location)
      connection.onconnectionstatechange = () => {
        if (!isCurrent()) return
        if (connection.connectionState === 'connected') {
          clearTimeout(timer)
          timer = setTimeout(verify, VERIFY_MS, location, isCurrent)
        } else if (['disconnected', 'failed'].includes(connection.connectionState)) {
          retry()
        }
      }
    } catch {
      if (isCurrent()) retry()
    }
  }

  function stop() {
    disconnect()
    return Promise.all([...sessionUrls].map(removeSession))
  }

  onState('connecting')
  connect()
  return { stop }
}
