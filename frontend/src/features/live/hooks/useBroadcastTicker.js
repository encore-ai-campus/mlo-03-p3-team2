import { onMounted, onUnmounted, readonly, ref } from 'vue'
import { broadcasts } from '../data/broadcastCatalog'

const now = ref(Date.now())

export const useNow = () => readonly(now)

// 데모 시청자 수와 예고 방송의 남은 시간을 주기적으로 갱신한다.
export function useBroadcastTicker() {
  let timers = []
  onMounted(() => {
    now.value = Date.now()
    timers = [
      setInterval(() => {
        for (const live of broadcasts.live) {
          live.viewers = Math.max(120, live.viewers + Math.floor(Math.random() * 116) - 40)
        }
      }, 3000),
      setInterval(() => { now.value = Date.now() }, 30000),
    ]
  })
  onUnmounted(() => timers.forEach(clearInterval))
}
