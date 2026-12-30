export function createProgress(show) {
  let pending
  let timer

  function reset() {
    clearTimeout(timer)
    pending = null
    show(false)
  }

  function start(to, from) {
    reset()
    if (to.path === from.path) return
    pending = to
    timer = setTimeout(() => show(true), 200)
  }

  function finish(to) {
    // 이전 이동의 취소 알림이 새 이동보다 늦게 올 수 있다.
    if (pending === to) reset()
  }

  return { start, finish }
}
