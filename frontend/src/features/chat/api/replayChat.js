const MAX_MESSAGES = 60

// 채팅 파일이 없는 예전 다시보기는 채팅 없이 재생한다.
export async function fetchReplayChat(routeKey) {
  const response = await fetch(`/media/replays/${encodeURIComponent(routeKey)}.json`)
  return response.ok ? response.json() : []
}

export function messagesAt(messages, position) {
  return messages.filter((message) => message.offset_sec <= position).slice(-MAX_MESSAGES)
}
