import assert from "node:assert/strict"
import test from "node:test"

import { createBroadcast, fetchBroadcastOptions, fetchBroadcastDetail, fetchBroadcastList, fetchRecentChat } from './console.js'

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


test('방송 생성은 Live API에 관리자 토큰과 필수 항목을 보내고 route_key를 반환한다', async (t) => {
  const payload = { title: '새 테스트 방송', channel_id: 2, category_id: 1 }
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, '/api/live/broadcasts')
    assert.equal(options.method, 'POST')
    assert.equal(options.headers.Authorization, 'Bearer test-admin')
    assert.deepEqual(JSON.parse(options.body), payload)
    return Response.json({ route_key: 'broadcast-test' }, { status: 201 })
  })
  assert.deepEqual(await createBroadcast(payload, 'test-admin'), { route_key: 'broadcast-test' })
})

test('방송 생성 폼 선택지는 User 채널·카테고리 API에서 읽는다', async (t) => {
  const replies = [
    ['/api/channels', [{ id: 2, name: 'CJ더마켓' }]],
    ['/api/categories', [{ id: 1, name: '푸드' }]],
  ]
  t.mock.method(globalThis, 'fetch', async (url) => {
    const [expectedUrl, body] = replies.shift()
    assert.equal(url, expectedUrl)
    return Response.json(body)
  })
  assert.deepEqual(await fetchBroadcastOptions(), {
    channels: [{ id: 2, name: 'CJ더마켓' }],
    categories: [{ id: 1, name: '푸드' }],
  })
})
