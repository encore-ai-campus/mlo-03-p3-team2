import assert from "node:assert/strict"
import test from "node:test"

import { fetchBroadcastDetail, fetchBroadcastList, fetchRecentChat } from './console.js'

test('관리자 방송 조회는 Live를 사용한다', async (t) => {
  const broadcast = { route_key: 'live/1' }
  const replies = [
    ['/api/live/broadcasts?type=live&limit=100&offset=0', { items: [broadcast] }],
    ['/api/live/broadcasts/live%2F1', broadcast],
    ['/api/live/broadcasts/live%2F1/chat', []],
  ]
  const fetchMock = t.mock.method(globalThis, 'fetch', async (url) => {
    const [path, body] = replies.shift()
    assert.equal(url, path)
    return Response.json(body)
  })
  assert.deepEqual(await fetchBroadcastList('live'), [broadcast])
  assert.deepEqual(await fetchBroadcastDetail('live/1'), broadcast)
  assert.deepEqual(await fetchRecentChat('live/1'), [])
  assert.equal(fetchMock.mock.callCount(), 3)
})
