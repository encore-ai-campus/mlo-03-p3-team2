import assert from 'node:assert/strict'
import test from 'node:test'
import { createProduct, fetchBroadcastDetail, fetchBroadcastList, fetchProductChannels, fetchRecentChat } from './console.js'

test('관리자 방송 조회는 Live를 사용하고 채널은 User에서 읽는다', async (t) => {
  const broadcast = { route_key: 'live/1' }
  const replies = [
    ['/api/live/broadcasts?type=live&limit=100&offset=0', { items: [broadcast] }],
    ['/api/live/broadcasts/live%2F1', broadcast],
    ['/api/live/broadcasts/live%2F1/chat', []],
    ['/api/channels', [{ id: 1, name: '채널' }]],
  ]
  const fetchMock = t.mock.method(globalThis, 'fetch', async (url) => {
    const [path, body] = replies.shift()
    assert.equal(url, path)
    return Response.json(body)
  })
  assert.deepEqual(await fetchBroadcastList('live'), [broadcast])
  assert.deepEqual(await fetchBroadcastDetail('live/1'), broadcast)
  assert.deepEqual(await fetchRecentChat('live/1'), [])
  assert.equal((await fetchProductChannels())[0].id, 1)
  assert.equal(fetchMock.mock.callCount(), 4)
})

test('상품 등록 요청에 관리자 토큰을 보내고 인증 실패를 표시한다', async (t) => {
  const product = { product_key: 'test' }
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, '/api/products')
    assert.equal(options.method, 'POST')
    assert.equal(options.headers.Authorization, 'Bearer test-admin')
    assert.deepEqual(JSON.parse(options.body), product)
    return Response.json({}, { status: 401 })
  })
  await assert.rejects(createProduct(product, 'test-admin'), /관리자 계정/)
})
