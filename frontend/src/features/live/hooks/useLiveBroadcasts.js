import { onMounted, onUnmounted } from 'vue'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { loadLiveBroadcasts } from '../data/broadcastCatalog'

const REFRESH_MS = 10_000

// 화면을 보고 있는 동안 새로 켜지거나 끝난 라이브를 목록에 반영한다.
export function useLiveBroadcasts() {
  let timer
  let request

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
    if (!current.signal.aborted) timer = setTimeout(refresh, REFRESH_MS)
  }

  onMounted(refresh)
  onUnmounted(stop)
  useEventListener(() => document, 'visibilitychange', refresh)
}
