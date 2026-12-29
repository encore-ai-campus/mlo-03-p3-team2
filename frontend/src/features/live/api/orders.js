import { requestJson } from '../../../shared/api.js'

export function createOrder(token) {
  return requestJson('/orders', {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export function fetchOrders(token, signal) {
  return requestJson('/orders', {
    headers: { Authorization: `Bearer ${token}` },
    signal,
  })
}
