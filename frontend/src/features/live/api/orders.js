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

export function createTestPayment(token, requestId, totalAmount) {
  return requestJson('/orders/test-payments', {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ request_id: requestId, total_amount: totalAmount }),
  })
}

export function changeOrderStatus(token, orderId, action) {
  return requestJson(`/orders/${orderId}/${action}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  })
}
