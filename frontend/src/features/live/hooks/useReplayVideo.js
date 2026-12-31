import { reactive, watch } from 'vue'
import { recordReplayView } from '../api/videoAssets.js'
import { playerSound } from '../data/playerSound.js'

// 영상이 있는 다시보기·숏클립의 진행바와 버튼을 <video> 상태에 맞춘다.
export function useReplayVideo(item, getVideo, { onEnded } = {}) {
  const isSupported = item.type === 'replay' || item.type === 'clip'
  let isViewRecorded = false
  const replay = reactive({
    isAvailable: isSupported && Boolean(item.video),
    hasError: false,
    isBuffering: isSupported && Boolean(item.video),
    isPaused: false,
    isMuted: playerSound.isMuted,
    position: 0,
    duration: item.sec,
  })

  if (isSupported) {
    watch(() => item.video, (video) => {
      if (video) {
        replay.hasError = false
        replay.isAvailable = true
        replay.isBuffering = true
      }
    })
  }

  function sync() {
    const video = getVideo()
    if (!video) return
    Object.assign(replay, {
      isAvailable: true,
      isPaused: video.paused,
      isBuffering: !video.paused && video.readyState < HTMLMediaElement.HAVE_FUTURE_DATA,
      isMuted: video.muted,
      position: video.currentTime,
      duration: video.duration || item.sec,
    })
  }

  async function handlePlaying() {
    sync()
    if (item.type !== 'replay' || isViewRecorded) return
    isViewRecorded = true
    const views = await recordReplayView(item.routeId)
    if (views !== null) item.views = views
  }

  function handleEnded() {
    sync()
    if (item.type === 'clip' && onEnded) onEnded()
  }

  function handleError() {
    Object.assign(replay, { isAvailable: false, isBuffering: false, hasError: true })
  }

  function seek(position) {
    const video = getVideo()
    if (!video) return
    video.currentTime = Math.min(Math.max(0, position), replay.duration)
    sync()
  }

  function togglePlay() {
    const video = getVideo()
    if (!video) return
    if (video.paused) video.play().catch(() => {})
    else video.pause()
  }

  function toggleAudio() {
    const video = getVideo()
    if (!video) return
    video.muted = !video.muted
    playerSound.isMuted = video.muted
  }

  const syncEvents = [
    'loadedmetadata', 'timeupdate', 'seeking', 'play', 'pause', 'volumechange',
    'waiting', 'canplay',
  ]
  const listeners = isSupported
    ? {
        ...Object.fromEntries(syncEvents.map((name) => [name, sync])),
        playing: handlePlaying,
        ended: handleEnded,
        error: handleError,
      }
    : {}

  return { replay, listeners, seek, togglePlay, toggleAudio }
}
