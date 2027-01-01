import { onMounted, onUnmounted, reactive } from 'vue'
import { isBroadcastEnded, recordWatch } from '../api/liveBroadcasts.js'
import { playerSound } from '../data/playerSound.js'
import { exchangeSdp } from '../webrtc/sdp.js'

// 2.5초, 5초, 10초로 늘리고, 시청자마다 ±20% 다르게 한다.
export function retryDelay(retryCount, random) {
  return 2500 * 2 ** Math.min(retryCount, 2) * (0.8 + random * 0.4)
}

// 라이브 영상을 받고, 끊기면 방송이 종료될 때까지 다시 연결한다.
export function useLiveStream(routeKey, video, { isPreview = false } = {}) {
  const viewer = reactive({
    status: '방송 연결 중', isLive: false, isBuffering: true, isMuted: isPreview || playerSound.isMuted,
    isEnded: false,
  })
  let peer
  let timer
  let retryCount = 0
  let isWatchRecorded = isPreview

  function play(stream) {
    video.value.srcObject = stream
    video.value.play().catch((error) => {
      if (error.name !== 'NotAllowedError') return
      // 브라우저가 소리 있는 자동 재생을 막으면 음소거로 다시 재생한다.
      viewer.isMuted = true
      video.value.muted = true
      video.value.play()
    })
  }

  function close() {
    clearTimeout(timer)
    timer = null
    peer?.close()
    peer = null
  }

  function finish() {
    viewer.isEnded = true
    close()
    Object.assign(viewer, { status: '방송 종료', isLive: false, isBuffering: false })
  }

  function end() {
    if (viewer.isEnded) return
    viewer.isEnded = true
    clearTimeout(timer)
    // 마지막 장면이 재생될 시간을 준다.
    timer = setTimeout(finish, 1000)
  }

  function retry() {
    if (viewer.isEnded) return
    close()
    // 미리보기는 연결에 실패하면 표지만 보여 준다.
    Object.assign(viewer, { status: '다시 연결 중', isLive: false, isBuffering: !isPreview })
    const pending = setTimeout(async () => {
      const ended = await isBroadcastEnded(routeKey)
      if (timer !== pending) return
      if (ended) finish()
      else connect()
    }, retryDelay(retryCount++, Math.random()))
    timer = pending
  }

  async function connect() {
    const current = new RTCPeerConnection()
    peer = current
    const stream = new MediaStream()
    for (const kind of ['video', 'audio']) {
      stream.addTrack(current.addTransceiver(kind, { direction: 'recvonly' }).receiver.track)
    }
    current.onconnectionstatechange = () => {
      if (current.connectionState === 'connected') {
        retryCount = 0
        play(stream)
      }
      if (['disconnected', 'failed'].includes(current.connectionState)) retry()
    }
    try {
      await exchangeSdp(current, `/media/${routeKey}/whep`)
    } catch {
      if (peer === current) retry()
    }
  }

  onMounted(connect)
  onUnmounted(close)

  return {
    viewer,
    end,
    handlePlaying: () => {
      if (viewer.isEnded) return
      Object.assign(viewer, { status: 'LIVE', isLive: true, isBuffering: false })
      // 다시 연결되어 재생될 때는 기록하지 않는다.
      if (isWatchRecorded) return
      isWatchRecorded = true
      recordWatch(routeKey)
    },
    handleWaiting: () => { if (!viewer.isEnded) viewer.isBuffering = true },
    toggleAudio: () => {
      viewer.isMuted = !viewer.isMuted
      playerSound.isMuted = viewer.isMuted
    },
  }
}
