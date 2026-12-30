import { requestJson } from '../../../shared/api.js'

const HISTORY_SIZE = 10
const MAX_MESSAGES = 60

export async function fetchRecentChat(routeKey) {
  const { ok, data } = await requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}/chat`)
  return ok ? data.slice(-HISTORY_SIZE) : []
}

// 불러오는 동안 실시간으로 받은 채팅과 겹치면 하나만 남긴다.
export function mergeMessages(current, added) {
  const byId = new Map([...current, ...added].map((message) => [message.id, message]))
  return [...byId.values()].sort((a, b) => a.id - b.id).slice(-MAX_MESSAGES)
}
