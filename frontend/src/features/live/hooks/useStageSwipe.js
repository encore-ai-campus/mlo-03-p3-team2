const WHEEL_LOCK_MS = 800
const MIN_WHEEL = 24
const MIN_SWIPE = 60

// 휠과 터치 스와이프로 위아래 방송을 넘긴다.
export function useStageSwipe(go) {
  let lastWheelAt = 0
  let start = null

  function handleWheel(event) {
    if (event.target.closest('.stage__chat')) return
    event.preventDefault()
    const now = Date.now()
    if (now - lastWheelAt < WHEEL_LOCK_MS || Math.abs(event.deltaY) < MIN_WHEEL) return
    lastWheelAt = now
    go(event.deltaY > 0 ? 1 : -1)
  }

  function handleTouchStart(event) {
    const isControl = event.target.closest(
      '.stage__chat, .stage__bottom, .stage__actions, button, input',
    )
    const { clientX: x, clientY: y } = event.touches[0]
    start = isControl ? null : { x, y }
  }

  function handleTouchEnd(event) {
    if (!start) return
    const dx = event.changedTouches[0].clientX - start.x
    const dy = event.changedTouches[0].clientY - start.y
    start = null
    if (Math.abs(dy) > MIN_SWIPE && Math.abs(dy) > Math.abs(dx)) go(dy < 0 ? 1 : -1)
  }

  return { handleWheel, handleTouchStart, handleTouchEnd }
}
