import { onMounted, onUnmounted, reactive } from 'vue'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { connectChat } from '../api/chatSocket'

const MAX_MESSAGES = 60

export function useChatMessages(broadcastKey, onNotice) {
  const chat = reactive({ messages: [], status: '', canSend: false })
  let connection
  let nextId = 0

  function connect() {
    connection?.close()
    connection = connectChat(broadcastKey, {
      onStatus(status, canSend) {
        Object.assign(chat, { status, canSend })
      },
      onNotice,
      onMessage({ login_id, body }) {
        chat.messages.push({ id: nextId++, login_id, body })
        if (chat.messages.length > MAX_MESSAGES) chat.messages.shift()
      },
    })
  }

  onMounted(connect)
  onUnmounted(() => connection?.close())
  useEventListener(() => window, 'pagehide', () => connection?.close())
  useEventListener(() => window, 'pageshow', (event) => { if (event.persisted) connect() })

  return { chat, sendMessage: (body) => connection?.send(body) ?? false }
}
