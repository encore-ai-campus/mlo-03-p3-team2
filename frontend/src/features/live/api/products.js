const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')

export async function searchProducts(keyword, { afterId, signal } = {}) {
  const params = new URLSearchParams({ q: keyword })
  if (afterId != null) params.set('after_id', String(afterId))

  const response = await fetch(`${apiBaseUrl}/products/search?${params}`, { signal })
  if (!response.ok) throw new Error('상품 검색 요청에 실패했습니다.')
  return response.json()
}
