const inputEvents = ['wheel', 'touchmove', 'pointerdown', 'keydown']

export function restorePosition(position, signal) {
  const hasRoom = () => document.documentElement.scrollHeight - window.innerHeight >= position.top
  if (signal.aborted) return false
  if (hasRoom()) return position

  return new Promise((resolve) => {
    const interval = setInterval(() => {
      if (hasRoom()) finish(position)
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
