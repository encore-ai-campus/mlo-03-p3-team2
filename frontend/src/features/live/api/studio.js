import { requestJson } from '../../../shared/api.js'

const errorMessages = {
  401: '관리자 계정으로 다시 로그인해 주세요.',
  403: '관리자 계정으로 다시 로그인해 주세요.',
  404: '송출할 수 있는 방송이 아닙니다.',
  409: '종료된 방송입니다. 새 방송을 만들어 주세요.',
}

async function requestSession(path, accessToken) {
  const { ok, status, data } = await requestJson(`/live/studio/${path}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${accessToken}` },
  }).catch(() => ({ ok: false }))
  if (!ok || !Number.isInteger(data?.id)) {
    throw new Error(errorMessages[status] ?? '송출 서버에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.')
  }
  return data
}

// 이미 송출을 시작한 방송이면 기존 세션을 돌려준다.
export const startSession = (routeKey, accessToken) =>
  requestSession(`${encodeURIComponent(routeKey)}/sessions/start`, accessToken)

export const endSession = (sessionId, accessToken) =>
  requestSession(`sessions/${sessionId}/end`, accessToken)
