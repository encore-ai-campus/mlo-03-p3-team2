import { onScopeDispose, toValue, watch } from 'vue'

const counts = new Map()

function change(name, delta) {
  const count = (counts.get(name) ?? 0) + delta
  counts.set(name, count)
  document.body.classList.toggle(name, count > 0)
}

// 여러 곳에서 같은 클래스를 켜도 마지막 사용처가 끌 때까지 유지한다.
export function useBodyClass(name, isActive) {
  let applied = false
  function apply(next) {
    if (next === applied) return
    applied = next
    change(name, next ? 1 : -1)
  }
  watch(() => Boolean(toValue(isActive)), apply, { immediate: true })
  onScopeDispose(() => apply(false))
}
