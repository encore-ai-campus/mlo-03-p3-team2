const MAX_QUANTITY = 99

// 할인율이 없는 상품은 원래 가격을 그대로 쓴다.
export const salePrice = ({ price, discount }) => (
  discount ? Math.round((price * (100 - discount)) / 100 / 10) * 10 : price
)

export const clampQuantity = (quantity) => Math.max(1, Math.min(MAX_QUANTITY, quantity))

// 보유 쿠폰 중 할인액이 가장 큰 하나만 적용한다.
export function couponDiscount(subtotal, ownedCoupons) {
  const options = []
  if (ownedCoupons.has('cp1') && subtotal >= 30000) {
    options.push({ amount: 5000, name: '첫 구매 쿠폰' })
  }
  if (ownedCoupons.has('cp4') && subtotal >= 50000) {
    const amount = Math.min(20000, Math.round((subtotal * 0.1) / 10) * 10)
    options.push({ amount, name: '장바구니 10%' })
  }
  return options.sort((a, b) => b.amount - a.amount)[0] ?? { amount: 0, name: '' }
}
