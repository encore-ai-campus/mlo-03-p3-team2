import { onMounted, onUnmounted, ref } from 'vue'

// 영상이 없는 다시보기와 숏클립에 예시 진행 시간을 표시한다.
export function useDemoProgress(item, { isEnabled, onClipEnd }) {
  const position = ref(item.type === 'replay' ? Math.floor(item.sec * 0.04) : 0)
  let timer
  const checkEnabled = () => (typeof isEnabled === 'function' ? isEnabled() : Boolean(isEnabled))

  function tick() {
    if (!checkEnabled()) return
    position.value += 1
    if (position.value < item.sec) return
    if (item.type === 'replay') position.value = item.sec
    else if (!onClipEnd()) position.value = 0
  }

  onMounted(() => { if (item.type === 'replay' || item.type === 'clip') timer = setInterval(tick, 1000) })
  onUnmounted(() => clearInterval(timer))

  return { position, seek: (next) => { position.value = Math.floor(next) } }
}
