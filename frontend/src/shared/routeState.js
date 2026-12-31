import { BROADCAST_PATHS } from '../features/live/data/broadcastPath.js'
import { queryText } from './query.js'

let keepScroll
let isGoingBack = false

export function queryLocation(route, patch) {
  const query = { ...route.query }
  for (const [key, value] of Object.entries(patch)) {
    if (value == null || value === '') delete query[key]
    else query[key] = value
  }
  return { path: route.path, query, hash: route.hash }
}

export function pageCount(value) {
  const pages = Number(queryText(value))
  return Number.isInteger(pages) ? Math.max(1, Math.min(pages, 10)) : 1
}

export function playerOrigin(path, state = {}) {
  const isPlayer = (address) => Object.values(BROADCAST_PATHS)
    .some(base => address?.startsWith(`${base}/`))
  if (!isPlayer(path)) return undefined
  return state.playerFrom ?? (state.back && !isPlayer(state.back) ? state.position - 1 : undefined)
}

export function overlayBackStep(state) {
  return Number.isInteger(state.overlayFrom) && state.overlayFrom < state.position
    ? state.overlayFrom - state.position : 0
}

export function consumeKeepScroll(to) {
  if (keepScroll?.fullPath !== to.fullPath) return false
  keepScroll = undefined
  return true
}

export function keepsScrollRestoration(to) {
  return keepScroll?.fullPath === to.fullPath && keepScroll.restoreScroll
}

export async function changeQuery(router, patch, { replace = false, overlay = false, restoreScroll = false } = {}) {
  const route = router.currentRoute.value
  const target = queryLocation(route, patch)
  const { fullPath } = router.resolve(target)
  if (fullPath === route.fullPath) return

  const history = window.history.state ?? {}
  const state = replace ? {} : {
    playerFrom: playerOrigin(route.path, history),
    overlayFrom: overlay ? history.position : history.overlayFrom,
  }
  // 교체한 주소에 팝업이 없으면 이전 열기 위치도 지운다.
  if (!['cart', 'sheet', 'create', 'preview'].some(key => queryText(target.query[key]))) {
    state.overlayFrom = null
  }
  const pending = { fullPath, restoreScroll }
  keepScroll = pending
  let succeeded = false
  try {
    const failure = await router[replace ? 'replace' : 'push']({ ...target, state })
    succeeded = failure === undefined
    return failure
  } finally {
    if (!succeeded && keepScroll === pending) keepScroll = undefined
  }
}

export function goBack(router, step, back = false) {
  if (isGoingBack) return
  isGoingBack = true
  // 기록을 이동할 수 없는 경우에도 다시 닫기를 시도할 수 있게 한다.
  const release = () => {
    clearTimeout(timer)
    stop()
    isGoingBack = false
  }
  const stop = router.afterEach(release)
  const timer = setTimeout(release, 1000)
  if (back) router.back()
  else router.go(step)
}

export function closeOverlay(router, keys) {
  if (isGoingBack) return
  const route = router.currentRoute.value
  if (!keys.some(key => key in route.query)) return
  const patch = Object.fromEntries(keys.map(key => [key, null]))
  const closedPath = router.resolve(queryLocation(route, patch)).fullPath
  const state = window.history.state ?? {}
  const step = overlayBackStep(state)
  if (step) return goBack(router, step)
  if (state.back === closedPath) return goBack(router, -1, true)
  return changeQuery(router, patch, { replace: true })
}
