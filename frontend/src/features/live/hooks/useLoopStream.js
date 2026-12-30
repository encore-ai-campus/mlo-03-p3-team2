import { onUnmounted, reactive } from 'vue'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { fetchClockOffset } from '../api/serverClock'
import { loopDrift, loopPosition } from '../data/loopPosition'
import { playerSound } from '../data/playerSound'

const MAX_DRIFT_SECONDS = 3
// 느린 네트워크에서 위치 이동만 되풀이하지 않도록 다시 맞추는 간격을 둔다.
const RESYNC_MS = 10_000

// 녹화 영상을 서버 시각에 맞춰 반복 재생해 라이브처럼 보여 준다.
export function useLoopStream(url, video, { isPreview = false } = {}) {
  const viewer = reactive({
    status: '방송 연결 중', isLive: false, isBuffering: true, isMuted: isPreview || playerSound.isMuted,
  })
  let clockOffset = 0
  let syncedAt = 0
  let isClosed = false

  function sync({ isForced = false } = {}) {
    const element = video.value
    if (!element?.duration || element.seeking) return
    if (!isForced && Date.now() - syncedAt < RESYNC_MS) return
    const expected = loopPosition(Date.now() + clockOffset, element.duration)
    if (loopDrift(element.currentTime, expected, element.duration) < MAX_DRIFT_SECONDS) return
    syncedAt = Date.now()
    element.currentTime = expected
  }

  async function play() {
    const element = video.value
    if (!element) return
    try {
      await element.play()
    } catch (error) {
      if (error.name !== 'NotAllowedError' || viewer.isMuted) return
      // 브라우저가 소리 있는 자동 재생을 막으면 음소거로 다시 재생한다.
      viewer.isMuted = true
      element.muted = true
      element.play().catch(() => {})
    }
  }

  async function start() {
    clockOffset = await fetchClockOffset(url)
    if (isClosed) return
    sync({ isForced: true })
    play()
  }

  function handleVisible() {
    if (document.hidden || !viewer.isLive) return
    sync({ isForced: true })
    play()
  }

  onUnmounted(() => { isClosed = true })
  useEventListener(() => document, 'visibilitychange', handleVisible)

  return {
    viewer,
    listeners: {
      loadedmetadata: start,
      timeupdate: () => sync(),
      playing: () => Object.assign(viewer, { status: 'LIVE', isLive: true, isBuffering: false }),
      waiting: () => { viewer.isBuffering = true },
      error: () => Object.assign(viewer, { status: '방송 연결 안 됨', isLive: false, isBuffering: false }),
    },
    toggleAudio: () => {
      viewer.isMuted = !viewer.isMuted
      playerSound.isMuted = viewer.isMuted
    },
  }
}
