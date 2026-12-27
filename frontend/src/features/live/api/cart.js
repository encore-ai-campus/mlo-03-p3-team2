import { requestJson } from '../../../shared/api'

export function fetchCart(token) {
  return requestJson('/cart', { headers: { Authorization: `Bearer ${token}` } })
}

export function addCartItem(token, productId, quantity) {
  return requestJson('/cart/items', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ product_id: productId, quantity }),
  })
}
