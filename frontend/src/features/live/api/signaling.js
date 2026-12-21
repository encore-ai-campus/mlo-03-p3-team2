const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')

export function connectSignaling({ broadcastKey = 'market', role, publisherKey, onMessage, onOpen, onClose }) {
  const signalingPath = `/live/broadcasts/${encodeURIComponent(broadcastKey)}/signaling`
  const url = new URL(apiBaseUrl + signalingPath, window.location.origin)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  const socket = new WebSocket(url)

  socket.onopen = () => {
    socket.send(JSON.stringify({ role, publisher_key: publisherKey }))
    onOpen?.()
  }
  socket.onmessage = (event) => onMessage(JSON.parse(event.data))
  socket.onclose = onClose

  return {
    send(message) {
      if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message))
    },
    close() {
      socket.onopen = null
      socket.onmessage = null
      socket.onclose = null
      socket.close()
    },
  }
}
