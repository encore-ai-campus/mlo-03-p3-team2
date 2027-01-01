import { requestJson } from '../../../shared/api.js'

export async function fetchProducts({ q = '', category, afterId = 0 }, signal) {
  const keyword = q.trim()
  const path = keyword ? '/products/search' : '/products'
  const params = new URLSearchParams({ limit: 20, after_id: afterId })
  if (keyword) params.set('q', keyword)
  if (category) params.set('category', category)
  const { ok, data } = await requestJson(`${path}?${params}`, { signal })
    .catch(() => ({ ok: false }))
  if (!ok || !Array.isArray(data?.items)) throw new Error('상품 목록을 불러오지 못했어요.')
  return { items: data.items, next_after_id: data.next_after_id ?? null }
}

export async function createProduct(product, accessToken, signal) {
  const { status, data } = await requestJson('/products', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(product),
    signal,
  })
  if (status === 401 || status === 403) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  if (status === 503) throw new Error('상품 저장 서비스를 사용할 수 없습니다. 잠시 후 다시 시도해 주세요.')
  if (status === 409) throw new Error('이미 사용 중인 상품 키입니다.')
  if (status === 422) throw new Error('상품 입력값을 확인해 주세요.')
  if (status !== 201 || !Number.isInteger(data?.id)) {
    throw new Error('저장 결과를 확인할 수 없습니다. 다시 저장하기 전에 상품 키로 등록 여부를 확인해 주세요.')
  }
  return data
}

export async function linkProduct(routeKey, productId, accessToken, signal, wait = 1000) {
  // 방금 저장한 상품이 Live에 반영될 때까지 몇 번 다시 시도한다.
  for (let tries = 1; ; tries += 1) {
    const { ok, status, data } = await requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}/products`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${accessToken}` },
      body: JSON.stringify({ product_ids: [productId] }),
      signal,
    }).catch(() => ({ ok: false }))
    if (ok) return
    if (status === 401) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
    if (status === 409) throw new Error('종료된 방송이거나 연결할 수 없는 상품입니다.')
    if (data?.error?.code !== 'PRODUCT_CATALOG_PENDING' || tries === 5) {
      throw new Error('방송에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.')
    }
    await new Promise((resolve) => setTimeout(resolve, wait))
  }
}

export function unlinkProduct(routeKey, productId, accessToken) {
  return changeProduct(routeKey, productId, accessToken, 'DELETE')
}

export function setRepresentativeProduct(routeKey, productId, accessToken) {
  return changeProduct(routeKey, productId, accessToken, 'PUT')
}

async function changeProduct(routeKey, productId, accessToken, method) {
  const path = `/live/broadcasts/${encodeURIComponent(routeKey)}/products/${productId}`
  const { status } = await requestJson(method === 'PUT' ? path + '/representative' : path, {
    method, headers: { Authorization: `Bearer ${accessToken}` },
  }).catch(() => ({}))
  if (status === 204) return
  if (status === 401) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  if (status === 409) throw new Error('종료된 방송의 상품은 바꿀 수 없습니다.')
  if (status === 404) throw new Error('이미 방송에서 빠진 상품입니다.')
  throw new Error('상품을 변경하지 못했어요. 잠시 후 다시 시도해 주세요.')
}

export async function createBroadcast(broadcast, accessToken, signal) {
  const { status, data } = await requestJson('/live/broadcasts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(broadcast),
    signal,
  })
  if (status === 401 || status === 403) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  if (status === 503) throw new Error('방송 생성 서비스를 사용할 수 없습니다. 잠시 후 다시 시도해 주세요.')
  if (status === 422) throw new Error('방송 제목과 카테고리를 확인해 주세요.')
  if (status !== 201 || !data?.route_key) {
    throw new Error('방송 생성 결과를 확인할 수 없습니다. 목록에서 등록 여부를 확인해 주세요.')
  }
  return data
}

export async function fetchBroadcastOptions(signal) {
  const { ok, data } = await requestJson('/live/broadcasts/options', { signal })
  if (!ok || !Array.isArray(data?.categories)) {
    throw new Error('카테고리를 불러오지 못했어요.')
  }
  return data
}

export async function fetchAdminVideos(kind, { afterId = 0, limit = 50, q = '' } = {}, signal) {
  const path = kind === 'clip' ? '/video/clips' : '/video/replays'
  const params = new URLSearchParams({ limit })
  if (afterId > 0) params.set('after_id', afterId)
  if (q.trim()) params.set('q', q.trim())
  const { ok, data } = await requestJson(`${path}?${params}`, { signal })
    .catch(() => ({ ok: false }))
  if (!ok || !Array.isArray(data?.items)) throw new Error('영상 목록을 불러오지 못했어요.')
  return { items: data.items, next_after_id: data.next_after_id ?? null }
}

export async function fetchBroadcastList(type, signal) {
  const params = new URLSearchParams({ type, limit: '100', offset: '0', sort: 'latest' })
  const { ok, data } = await requestJson(`/live/broadcasts?${params}`, { signal })
    .catch(() => ({ ok: false }))
  if (!ok || !Array.isArray(data?.items)) throw new Error('방송 목록을 불러오지 못했어요.')
  return data.items
}

export async function fetchBroadcastDetail(routeKey, signal) {
  const { ok, data } = await requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}`, { signal })
    .catch(() => ({ ok: false }))
  if (!ok || !data?.route_key) throw new Error('방송 정보를 불러오지 못했어요.')
  return data
}

export async function removeBroadcast(routeKey, accessToken) {
  const { ok, status } = await requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${accessToken}` },
  }).catch(() => ({ ok: false }))
  if (status === 401) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  if (status === 409) throw new Error('이미 시작한 방송은 제거할 수 없습니다.')
  if (!ok) throw new Error('방송을 제거하지 못했어요. 잠시 후 다시 시도해 주세요.')
}

export async function fetchRecentChat(routeKey, signal) {
  const { ok, data } = await requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}/chat`, { signal })
    .catch(() => ({ ok: false }))
  if (!ok || !Array.isArray(data)) throw new Error('최근 채팅을 불러오지 못했어요.')
  return data
}

// body가 null이면 공지를 내린다.
export async function saveNotice(routeKey, body, accessToken) {
  const { ok, status } = await requestJson(`/live/broadcasts/${encodeURIComponent(routeKey)}/notice`, {
    method: body === null ? 'DELETE' : 'PUT',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${accessToken}` },
    body: body === null ? undefined : JSON.stringify({ body }),
  }).catch(() => ({ ok: false }))
  if (status === 401) throw new Error('관리자 계정으로 다시 로그인해 주세요.')
  if (!ok) throw new Error('공지를 반영하지 못했어요. 잠시 후 다시 시도해 주세요.')
}
