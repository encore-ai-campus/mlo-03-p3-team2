import { requestJson } from '../../../shared/api'

export function fetchCart(token) {
  return requestJson('/cart', { headers: { Authorization: `Bearer ${token}` } })
}

export function addCartItem(token, productId, quantity, broadcastId) {
  return requestJson('/cart/items', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ product_id: productId, quantity, source_broadcast_id: broadcastId }),
  })
}

export function updateCartItem(token, productId, quantity) {
  return requestJson(`/cart/items/${productId}`, {
    method: 'PATCH',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ quantity }),
  })
}

export function deleteCartItem(token, productId) {
  return requestJson(`/cart/items/${productId}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${token}` },
  })
}
