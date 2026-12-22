import { onMounted, onUnmounted } from 'vue'

export function useEventListener(getTarget, type, handler, options) {
  let target
  onMounted(() => {
    target = getTarget()
    target.addEventListener(type, handler, options)
  })
  onUnmounted(() => target?.removeEventListener(type, handler, options))
}
