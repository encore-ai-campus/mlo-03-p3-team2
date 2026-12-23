import { requestJson } from '../../../shared/api.js'

function isRootRelative(url) {
  return typeof url === 'string' && /^\/(?!\/)/.test(url) && !/[\\\t\r\n]/.test(url)
}

// 임시 쇼츠 API를 호출한다. 실패하면 기존 데모 클립을 유지한다.
export async function fetchTempShorts(signal) {
  try {
    const { ok, data } = await requestJson('/temp/shorts', { signal })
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
