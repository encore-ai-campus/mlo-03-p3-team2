import { requestJson } from '../../../shared/api.js'

function isRootRelative(url) {
  return typeof url === 'string' && /^\/(?!\/)/.test(url) && !/[\\\t\r\n]/.test(url)
}

// 임시 쇼츠 API를 호출한다. 실패하면 기존 데모 클립을 유지한다.
export async function fetchTempShorts(signal, { shuffle = false, limit = null } = {}) {
  try {
    const params = new URLSearchParams()
    if (shuffle) params.set('shuffle', 'true')
    if (Number.isInteger(limit) && limit > 0) params.set('limit', String(limit))
    const query = params.toString()
    const path = query ? `/temp/shorts?${query}` : '/temp/shorts'
    const { ok, data } = await requestJson(path, { signal })
    if (!ok || !Array.isArray(data)) return []
    return data
      .filter((item) => isRootRelative(item?.video_url))
      .map((item) => ({
        ...item,
        thumbnail_url: isRootRelative(item.thumbnail_url) ? item.thumbnail_url : null,
      }))
  } catch {
    return []
  }
}
