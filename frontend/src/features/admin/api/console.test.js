import assert from "node:assert/strict"
import test from "node:test"

import { createBroadcast, createProduct, fetchAdminVideos, fetchBroadcastOptions, fetchBroadcastDetail, fetchBroadcastList, fetchProducts, fetchRecentChat, linkProduct, removeBroadcast, saveNotice, setRepresentativeProduct, unlinkProduct } from './console.js'

test('방송 상품은 검색어 유무에 따라 목록이나 검색에 카테고리와 커서를 보낸다', async (t) => {
  const page = { items: [{ id: 7 }], next_after_id: 7 }
  const { mock } = t.mock.method(globalThis, 'fetch', async () => Response.json({ ...page, total_count: 30 }))
  assert.deepEqual(await fetchProducts({ category: 'meat' }), page)
  await fetchProducts({ q: '한우', category: 'meat', afterId: 7 })
  await fetchProducts({ q: '한우', category: '' })
  assert.deepEqual(mock.calls.map(call => decodeURIComponent(call.arguments[0])), [
    '/api/products?limit=20&after_id=0&category=meat',
    '/api/products/search?limit=20&after_id=7&q=한우&category=meat',
    '/api/products/search?limit=20&after_id=0&q=한우',
  ])
})

test('숏클립은 기본 개수로 조회하고 다음 커서가 없으면 null을 반환한다', async (t) => {
  const items = [{ route_key: 'clip-1' }]
  t.mock.method(globalThis, 'fetch', async (url) => {
    assert.equal(url, '/api/video/clips?limit=50')
    return Response.json({ items })
  })
  assert.deepEqual(await fetchAdminVideos('clip'), { items, next_after_id: null })
})

test('다시보기는 커서와 공백을 제거한 검색어를 보내고 다음 커서를 반환한다', async (t) => {
  const signal = new AbortController().signal
  const page = { items: [{ id: 23 }], next_after_id: 23 }
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    const { pathname, searchParams } = new URL(url, 'https://example.com')
    assert.equal(pathname, '/api/video/replays')
    assert.deepEqual(Object.fromEntries(searchParams), { limit: '10', after_id: '13', q: '봄 & 여름' })
    assert.equal(options.signal, signal)
    return Response.json(page)
  })
  assert.deepEqual(await fetchAdminVideos('replay', { afterId: 13, limit: 10, q: ' 봄 & 여름 ' }, signal), page)
})

test('영상 조회 실패와 잘못된 목록 응답은 오류로 처리한다', async (t) => {
  const responses = [Response.json({ items: [] }, { status: 503 }), Response.json({ items: {} })]
  t.mock.method(globalThis, 'fetch', async () => responses.shift())
  await assert.rejects(fetchAdminVideos('clip'), /영상 목록을 불러오지 못했어요/)
  await assert.rejects(fetchAdminVideos('replay'), /영상 목록을 불러오지 못했어요/)
})

test('관리자 방송 조회는 Live를 사용한다', async (t) => {
  const broadcast = { route_key: 'live/1' }
  const replies = [
    ['/api/live/broadcasts?type=live&limit=100&offset=0&sort=latest', { items: [broadcast] }],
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

test('상품 연결은 Live 반영을 기다려 다시 시도하고 다른 실패는 바로 알린다', async (t) => {
  const pending = () => Response.json({ error: { code: 'PRODUCT_CATALOG_PENDING' } }, { status: 503 })
  const responses = [
    pending(), Response.json([{ product_id: 7, display_order: 0 }]),
    pending(), pending(), pending(), pending(), pending(),
    Response.json({}, { status: 409 }), Response.json({}, { status: 401 }), Response.json({}, { status: 503 }),
  ]
  const { mock } = t.mock.method(globalThis, 'fetch', async () => responses.shift())
  const link = () => linkProduct('live/1', 7, 'test-admin', undefined, 0)
  await link()
  const [url, options] = mock.calls[1].arguments
  assert.equal(url, '/api/live/broadcasts/live%2F1/products')
  assert.equal(options.method, 'POST')
  assert.equal(options.headers.Authorization, 'Bearer test-admin')
  assert.equal(options.body, '{"product_ids":[7]}')
  await assert.rejects(link(), /연결하지 못했습니다/)
  assert.equal(mock.callCount(), 7)
  await assert.rejects(link(), /종료된 방송/)
  await assert.rejects(link(), /다시 로그인/)
  await assert.rejects(link(), /연결하지 못했습니다/)
  assert.equal(mock.callCount(), 10)
})

test('관리자 토큰으로 상품을 빼거나 대표로 지정하고 실패 이유를 알린다', async (t) => {
  const statuses = [204, 204, 401, 409, 404, 500]
  const { mock } = t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: statuses.shift() }))
  const remove = () => unlinkProduct('live/1', 7, 'test-admin')
  const promote = () => setRepresentativeProduct('live/1', 7, 'test-admin')
  await remove()
  await promote()
  const path = '/api/live/broadcasts/live%2F1/products/7'
  assert.deepEqual(mock.calls.map(({ arguments: [url, options] }) => [
    url, options.method, options.headers.Authorization,
  ]), [
    [path, 'DELETE', 'Bearer test-admin'],
    [path + '/representative', 'PUT', 'Bearer test-admin'],
  ])
  await assert.rejects(remove(), { message: '관리자 계정으로 다시 로그인해 주세요.' })
  await assert.rejects(promote(), { message: '종료된 방송의 상품은 바꿀 수 없습니다.' })
  await assert.rejects(remove(), { message: '이미 방송에서 빠진 상품입니다.' })
  await assert.rejects(promote(), { message: '상품을 변경하지 못했어요. 잠시 후 다시 시도해 주세요.' })
})

test('공지는 관리자 토큰으로 저장하거나 내리고 실패를 알린다', async (t) => {
  const responses = [
    Response.json({ body: '무료배송' }), new Response(null, { status: 204 }),
    Response.json({}, { status: 401 }), Response.json({}, { status: 503 }),
  ]
  const { mock } = t.mock.method(globalThis, 'fetch', async () => responses.shift())
  await saveNotice('live/1', '무료배송', 'test-admin')
  await saveNotice('live/1', null, 'test-admin')
  const [put, remove] = mock.calls.map((call) => call.arguments)
  assert.equal(put[0], '/api/live/broadcasts/live%2F1/notice')
  assert.equal(put[1].method, 'PUT')
  assert.equal(put[1].headers.Authorization, 'Bearer test-admin')
  assert.equal(put[1].body, '{"body":"무료배송"}')
  assert.equal(remove[1].method, 'DELETE')
  assert.equal(remove[1].body, undefined)
  await assert.rejects(saveNotice('live/1', null, 'test-admin'), /다시 로그인/)
  await assert.rejects(saveNotice('live/1', null, 'test-admin'), /반영하지 못했어요/)
})

test('방송 제거는 관리자 토큰으로 요청하고 이미 시작한 방송을 알린다', async (t) => {
  const responses = [new Response(null, { status: 204 }), Response.json({}, { status: 409 })]
  const { mock } = t.mock.method(globalThis, 'fetch', async () => responses.shift())
  await removeBroadcast('live/1', 'test-admin')
  const [url, options] = mock.calls[0].arguments
  assert.equal(url, '/api/live/broadcasts/live%2F1')
  assert.equal(options.method, 'DELETE')
  assert.equal(options.headers.Authorization, 'Bearer test-admin')
  await assert.rejects(removeBroadcast('live/1', 'test-admin'), /이미 시작한 방송/)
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

test('방송 생성은 Live API에 관리자 토큰과 필수 항목을 보내고 route_key를 반환한다', async (t) => {
  const payload = { title: '새 테스트 방송', category_id: 1 }
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, '/api/live/broadcasts')
    assert.equal(options.method, 'POST')
    assert.equal(options.headers.Authorization, 'Bearer test-admin')
    assert.deepEqual(JSON.parse(options.body), payload)
    return Response.json({ route_key: 'broadcast-test' }, { status: 201 })
  })
  assert.deepEqual(await createBroadcast(payload, 'test-admin'), { route_key: 'broadcast-test' })
})

test('방송 생성 폼 선택지는 Live 카테고리 API에서 읽는다', async (t) => {
  const options = {
    categories: [{ id: 1, name: 'Food' }],
  }
  t.mock.method(globalThis, 'fetch', async (url) => {
    assert.equal(url, '/api/live/broadcasts/options')
    return Response.json(options)
  })
  assert.deepEqual(await fetchBroadcastOptions(), options)
})
