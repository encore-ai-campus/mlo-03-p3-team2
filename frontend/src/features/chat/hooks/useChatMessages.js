import { onMounted, onUnmounted, reactive } from 'vue'
import { useEventListener } from '../../../shared/hooks/useEventListener.js'
import { connectChat } from '../api/chatSocket.js'
import { fetchRecentChat, mergeMessages } from '../api/recentChat.js'

export function useChatMessages(broadcastKey, onNotice, onProducts, onLikes, onEnded) {
  const chat = reactive({ messages: [], status: '', canSend: false, isLoading: true, viewers: 0 })
  let connection

  function stopLoading() {
    chat.isLoading = false
  }

  function add(messages) {
    chat.messages = mergeMessages(chat.messages, messages)
  }

  function connect() {
    connection?.close()
    connection = connectChat(broadcastKey, {
      onStatus(status, canSend) {
        Object.assign(chat, { status, canSend })
      },
      onNotice,
      onProducts,
      onLikes,
      onEnded,
      onViewers: (count) => { chat.viewers = count },
      onMessage: (message) => add([message]),
      // 처음 들어오거나 다시 연결되면 앞선 채팅을 채운다.
      onReady: () => fetchRecentChat(broadcastKey).then(add).catch(() => {}).finally(stopLoading),
      onDisconnect: stopLoading,
    })
  }

  onMounted(connect)
  onUnmounted(() => connection?.close())
  useEventListener(() => window, 'pagehide', () => connection?.close())
  useEventListener(() => window, 'pageshow', (event) => { if (event.persisted) connect() })

  return { chat, sendMessage: (body) => connection?.send(body) ?? false }
}
