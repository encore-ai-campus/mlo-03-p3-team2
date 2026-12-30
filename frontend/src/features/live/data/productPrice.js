// 실제로 깎인 상품만 할인율과 정가를 돌려준다. 할인이 없으면 0%를 표시하지 않는다.
export function priceInfo(product) {
  const price = product.sale_price ?? product.price ?? product.list_price ?? 0
  const isDiscounted = product.discount_rate > 0 && product.list_price > price
  return {
    price,
    rate: isDiscounted ? product.discount_rate : null,
    original: isDiscounted ? product.list_price : null,
  }
}
