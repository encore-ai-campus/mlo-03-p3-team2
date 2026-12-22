import { webSocketUrl } from '../../../shared/api'

export function connectSignaling({ broadcastKey, role, onMessage, onClose }) {
  const url = webSocketUrl(`/live/broadcasts/${encodeURIComponent(broadcastKey)}/signaling`)
  const socket = new WebSocket(url)

  socket.onopen = () => socket.send(JSON.stringify({ role }))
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
