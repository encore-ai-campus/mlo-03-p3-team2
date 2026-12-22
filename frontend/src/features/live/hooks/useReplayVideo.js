import { reactive } from 'vue'
import { playerSound } from '../data/playerSound'

// 영상이 있는 다시보기의 진행바와 버튼을 <video> 상태에 맞춘다.
export function useReplayVideo(item, getVideo) {
  const isAvailable = item.type === 'replay' && Boolean(item.video)
  const replay = reactive({
    isAvailable,
    hasError: false,
    isPaused: false,
    isMuted: playerSound.isMuted,
    position: 0,
    duration: item.sec,
  })

  function sync() {
    const video = getVideo()
    if (!video) return
    Object.assign(replay, {
      isPaused: video.paused,
      isMuted: video.muted,
      position: video.currentTime,
      duration: video.duration || item.sec,
    })
  }

  function handleError() {
    Object.assign(replay, { isAvailable: false, hasError: true })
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
    'loadedmetadata', 'timeupdate', 'seeking', 'play', 'pause', 'ended', 'volumechange',
  ]
  const listeners = isAvailable
    ? { ...Object.fromEntries(syncEvents.map((name) => [name, sync])), error: handleError }
    : {}

  return { replay, listeners, seek, togglePlay, toggleAudio }
}
