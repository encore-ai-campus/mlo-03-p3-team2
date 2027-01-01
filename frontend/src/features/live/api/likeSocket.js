import { webSocketUrl } from '../../../shared/api.js'

const MIN_RETRY_MS = 1000
const MAX_RETRY_MS = 30000
const CLOSE_NOT_ALLOWED = 1008

export function connectLikes(routeKey, { onReady, onLike }) {
  const url = webSocketUrl(`/live/broadcasts/${encodeURIComponent(routeKey)}/likes`)
  let socket
  let retry
  let delay = MIN_RETRY_MS

  function open() {
    if (typeof WebSocket === 'undefined') return
    const connection = new WebSocket(url)
    socket = connection
    connection.onmessage = ({ data }) => {
      if (socket !== connection) return
      let event
      try {
        event = JSON.parse(data)
      } catch {
        return
      }
      if (event?.type === 'ready') {
        delay = MIN_RETRY_MS
        onReady(event)
      } else if (event?.type === 'like') {
        onLike(event)
      }
    }
    connection.onclose = ({ code }) => {
      if (socket !== connection) return
      socket = undefined
      if (code === CLOSE_NOT_ALLOWED) return
      retry = setTimeout(open, delay)
      delay = Math.min(delay * 2, MAX_RETRY_MS)
    }
  }

  open()
  return {
    close() {
      clearTimeout(retry)
      const connection = socket
      socket = undefined
      connection?.close()
    },
  }
}
