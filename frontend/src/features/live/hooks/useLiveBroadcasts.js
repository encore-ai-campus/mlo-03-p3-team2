import { onMounted, onUnmounted, watch } from 'vue'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { broadcasts, catalogState, hideLive, loadLiveBroadcasts } from '../data/broadcastCatalog'

const REFRESH_MS = 10_000

// 화면을 보고 있는 동안 새로 켜지거나 끝난 라이브를 목록에 반영한다.
export function useLiveBroadcasts() {
  let timer
  let request
  let isFirstLoad = true

  watch(hideLive, (hidden, wasHidden, onCleanup) => {
    if (isFirstLoad || !wasHidden || hidden || !broadcasts.live.length) return
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

    catalogState.live.isStarting = true
    const finish = () => { catalogState.live.isStarting = false }
    const startTimer = setTimeout(finish, 2000)
    // 방송이 끝나거나 홈을 떠나면 시작 연출도 정리한다.
    onCleanup(() => {
      clearTimeout(startTimer)
      finish()
    })
  }, { flush: 'sync' })

  function stop() {
    clearTimeout(timer)
    request?.abort()
  }

  async function refresh() {
    stop()
    if (document.hidden) return
    const current = new AbortController()
    request = current
    // 조회에 실패하면 이전 목록을 그대로 두고 다음 차례에 다시 조회한다.
    await loadLiveBroadcasts(current.signal).catch(() => {})
    if (current.signal.aborted) return
    isFirstLoad = false
    timer = setTimeout(refresh, REFRESH_MS)
  }

  onMounted(refresh)
  onUnmounted(stop)
  useEventListener(() => document, 'visibilitychange', refresh)
}
