export const DEFAULT_OMNI_SHOP_URL = 'https://www.omni.o-r.kr'

const OMNI_SHOP_URL = import.meta.env?.VITE_OMNI_SHOP_URL ?? DEFAULT_OMNI_SHOP_URL

export function omniUrl(product, baseUrl = OMNI_SHOP_URL) {
  const match = /^omni-([1-9]\d*)$/.exec(product?.product_key)
  if (!match || !baseUrl) return null
  const origin = baseUrl.replace(/\/+$/, '')
  return `${origin}/?page=${encodeURIComponent('상품 상세')}&id=${match[1]}`
}
