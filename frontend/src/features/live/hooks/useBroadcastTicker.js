import { onMounted, onUnmounted } from 'vue'
import { broadcasts } from '../data/broadcastCatalog'

// 데모 라이브의 시청자 수를 주기적으로 갱신한다.
export function useBroadcastTicker() {
  let timer
  onMounted(() => {
    timer = setInterval(() => {
      for (const live of broadcasts.live) {
        if (live.isStudio) continue
        live.viewers = Math.max(120, live.viewers + Math.floor(Math.random() * 116) - 40)
      }
    }, 3000)
  })
  onUnmounted(() => clearInterval(timer))
}
