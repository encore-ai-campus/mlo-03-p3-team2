import { onMounted, onUnmounted, reactive, shallowRef } from 'vue'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { connectSignaling } from '../api/signaling'
import { playerSound } from '../data/playerSound'
import { createLivePeer } from '../webrtc/livePeer'

// 스튜디오에서 송출하는 영상을 받는다. 영상 요소는 playing 이벤트에 handlePlaying을 연결한다.
export function useStudioStream(broadcastKey, video, { isPreview = false } = {}) {
  const stream = shallowRef(null)
  const viewer = reactive({
    status: '방송 연결 중', isLive: false, isMuted: isPreview || playerSound.isMuted,
  })
  let peer
  let signaling

  function setStatus(status, isLive = false) {
    Object.assign(viewer, { status, isLive })
  }

  function disconnectPeer(status) {
    peer?.close()
    peer = undefined
    stream.value = null
    setStatus(status)
  }

  function handleTrack(media) {
    stream.value = media
    // 영상 요소에 바로 연결해야 재생 실패를 같은 스트림 기준으로 확인할 수 있다.
    video.value.srcObject = media
    video.value.play().catch(() => {
      if (stream.value !== media || viewer.isMuted) return undefined
      // 브라우저가 소리 있는 자동 재생을 막으면 음소거로 다시 재생한다.
      viewer.isMuted = true
      video.value.muted = true
      return video.value.play().catch(() => {})
    })
  }

  function handleMessage(message) {
    if (message.type === 'waiting' || message.type === 'broadcast_ended') {
      disconnectPeer(message.type === 'waiting' ? '방송 대기 중' : '방송 종료')
      return
    }
    if (message.type !== 'offer' && message.type !== 'candidate') return
    peer ??= createLivePeer({
      peerId: message.peer_id,
      send: (signal) => signaling?.send(signal),
      onTrack: handleTrack,
      onState(state) {
        if (state === 'failed') disconnectPeer('영상 연결 실패')
      },
      onError: () => disconnectPeer('영상 연결 실패'),
    })
    peer.receive(message)
  }

  function disconnect() {
    signaling?.close()
    signaling = undefined
    disconnectPeer('방송 연결 중')
  }

  function connect() {
    disconnect()
    try {
      signaling = connectSignaling({
        broadcastKey,
        role: 'viewer',
        isPreview,
        onMessage: handleMessage,
        onClose: () => disconnectPeer('방송 서버 연결 안 됨'),
      })
    } catch {
      disconnectPeer('방송 서버 연결 안 됨')
    }
  }

  onMounted(connect)
  onUnmounted(disconnect)
  useEventListener(() => window, 'pagehide', disconnect)
  useEventListener(() => window, 'pageshow', (event) => { if (event.persisted) connect() })

  return {
    stream,
    viewer,
    handlePlaying: () => setStatus('LIVE', true),
    toggleAudio: () => {
      viewer.isMuted = !viewer.isMuted
      playerSound.isMuted = viewer.isMuted
    },
  }
}
