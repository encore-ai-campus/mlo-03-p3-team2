import { requestJson } from '../../../shared/api.js'

const CHANNELS_PATH = '/admin/channels'

function errorMessage(status, data) {
  if (status === 401 || status === 403) return '관리자 계정으로 다시 로그인해 주세요.'
  if (status === 503) return '채널 저장 서비스를 사용할 수 없습니다. 잠시 후 다시 시도해 주세요.'
  if (status === 422) return data?.error?.message || '채널 정보를 확인해 주세요.'
  return data?.error?.message || '채널 정보를 처리하지 못했습니다.'
}

export async function fetchChannels(accessToken, signal) {
  const { status, data } = await requestJson(CHANNELS_PATH, {
    headers: { Authorization: `Bearer ${accessToken}` },
    signal,
  })
  if (status !== 200 || !Array.isArray(data)) throw new Error(errorMessage(status, data))
  return data
}

export async function saveChannel(channelId, channel, accessToken, signal) {
  const isEditing = Number.isInteger(channelId)
  const { status, data } = await requestJson(
    isEditing ? `${CHANNELS_PATH}/${channelId}` : CHANNELS_PATH,
    {
      method: isEditing ? 'PATCH' : 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${accessToken}`,
      },
      body: JSON.stringify(channel),
      signal,
    },
  )
  const expectedStatus = isEditing ? 200 : 201
  if (status !== expectedStatus || !Number.isInteger(data?.id)) {
    throw new Error(errorMessage(status, data))
  }
  return data
}
