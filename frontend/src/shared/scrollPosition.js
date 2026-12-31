const inputEvents = ['wheel', 'touchmove', 'pointerdown', 'keydown']

export function restorePosition(position, signal) {
  // 스켈레톤이 실제 목록으로 바뀌면 높이가 달라지므로 로딩이 끝날 때까지 기다린다.
  const canRestore = () => !document.querySelector('.loading-status')
    && document.documentElement.scrollHeight - window.innerHeight >= Math.floor(position.top)
  if (signal.aborted) return false
  if (canRestore()) return position

  return new Promise((resolve) => {
    const interval = setInterval(() => {
      if (canRestore()) finish(position)
    }, 50)
    const timeout = setTimeout(() => finish(position), 3000)
    const cancel = () => finish(false)

    function finish(result) {
      clearInterval(interval)
      clearTimeout(timeout)
      signal.removeEventListener('abort', cancel)
      for (const type of inputEvents) window.removeEventListener(type, cancel, { capture: true })
      resolve(result)
    }

    signal.addEventListener('abort', cancel)
    for (const type of inputEvents) window.addEventListener(type, cancel, { capture: true, passive: true })
  })
}
