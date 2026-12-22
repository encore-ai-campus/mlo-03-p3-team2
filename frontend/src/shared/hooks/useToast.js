import { reactive, readonly } from 'vue'

const DURATION_MS = 2400
const state = reactive({ message: '', action: null, isVisible: false })
let timer

function hideToast() {
  clearTimeout(timer)
  state.isVisible = false
}

function showToast(message, action = null) {
  Object.assign(state, { message, action, isVisible: true })
  clearTimeout(timer)
  timer = setTimeout(hideToast, DURATION_MS)
}

export function useToast() {
  return { toast: readonly(state), showToast }
}
