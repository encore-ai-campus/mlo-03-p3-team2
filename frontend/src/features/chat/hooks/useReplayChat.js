import { computed, onMounted, shallowRef } from 'vue'
import { fetchReplayChat, messagesAt } from '../api/replayChat'

export function useReplayChat(routeKey, getPosition) {
  const messages = shallowRef([])
  onMounted(async () => {
    messages.value = await fetchReplayChat(routeKey).catch(() => [])
  })
  return computed(() => messagesAt(messages.value, getPosition()))
}
