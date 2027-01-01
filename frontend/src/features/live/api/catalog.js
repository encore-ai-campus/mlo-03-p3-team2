import { requestJson } from '../../../shared/api.js'

const PRODUCT_ERROR = '상품 정보를 불러오지 못했어요. 백엔드와 DB 실행 상태를 확인해 주세요.'
const BROADCAST_ERROR = '방송을 불러오지 못했어요.'
export const SEARCH_PAGE_SIZE = 20

async function fetchPage(path, params, signal, errorMessage) {
  const query = new URLSearchParams(params)
  const { ok, data } = await requestJson(`${path}?${query}`, { signal })
    .catch(() => ({ ok: false }))
  if (!ok || !Array.isArray(data?.items)) throw new Error(errorMessage)
  return data
}

function searchParams(keyword, page) {
  const offset = Math.min((page - 1) * SEARCH_PAGE_SIZE, Number.MAX_SAFE_INTEGER)
  return { q: keyword, limit: SEARCH_PAGE_SIZE, offset }
}

export const searchProducts = (keyword, page, signal) => (
  fetchPage('/products/search', searchParams(keyword, page), signal, PRODUCT_ERROR)
)

export async function recordSearch(keyword) {
  return requestJson('/search-events', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ event_id: crypto.randomUUID(), keyword }),
    keepalive: true,
  })
}

export async function getProduct(productId, signal) {
  const { ok, data } = await requestJson(`/products/${productId}`, { signal })
    .catch(() => ({ ok: false }))
  if (!ok || !data?.id) throw new Error(PRODUCT_ERROR)
  return data
}

export function recordProductView(productId, broadcastId, signal) {
  const body = JSON.stringify({
    view_id: crypto.randomUUID(),
    product_id: productId,
    broadcast_id: broadcastId,
  })
  const send = () => requestJson('/product-views', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body,
    signal,
  })
  return send().catch(() => signal.aborted ? undefined : send())
}

export const searchBroadcasts = (keyword, page, signal) => (
  fetchPage('/live/broadcasts/search', searchParams(keyword, page), signal, BROADCAST_ERROR)
)

async function fetchList(path, signal) {
  const { ok, data } = await requestJson(path, { signal })
  if (!ok || !Array.isArray(data)) throw new Error('목록을 불러오지 못했어요.')
  return data
}

export const fetchCategories = (signal) => fetchList('/categories', signal)
export const fetchPopularKeywords = (signal) => fetchList('/popular-keywords', signal)
