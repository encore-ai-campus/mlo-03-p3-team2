import { requestJson } from '../../../shared/api.js'

export function fetchDashboard(accessToken, signal) {
  return requestJson('/admin/dashboard', {
    headers: { Authorization: `Bearer ${accessToken}` },
    signal,
  })
}

export function fetchRealtimeBroadcasts(accessToken, signal) {
  return requestJson('/admin/broadcasts/realtime', {
    headers: { Authorization: `Bearer ${accessToken}` },
    signal,
  })
}
