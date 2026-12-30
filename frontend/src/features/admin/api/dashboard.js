import { requestJson } from '../../../shared/api.js'

export function fetchDashboard(accessToken, signal) {
  return requestJson('/admin/dashboard', {
    headers: { Authorization: `Bearer ${accessToken}` },
    signal,
  })
}

export function fetchRealtimeBroadcasts(accessToken, signal, routeKey) {
  const query = routeKey == null ? '' : `?route_key=${encodeURIComponent(routeKey)}`
  return requestJson(`/admin/broadcasts/realtime${query}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    signal,
  })
}
