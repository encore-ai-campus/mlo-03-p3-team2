import assert from "node:assert/strict"
import test from "node:test"

import { createBroadcast, fetchAdminVideos, fetchBroadcastOptions, fetchBroadcastDetail, fetchBroadcastList, fetchRecentChat } from './console.js'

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

test('방송 생성 폼 선택지는 Live 채널·카테고리 API에서 읽는다', async (t) => {
  const options = {
    channels: [{ id: 2, name: 'CJ' }],
    categories: [{ id: 1, name: 'Food' }],
  }
  t.mock.method(globalThis, 'fetch', async (url) => {
    assert.equal(url, '/api/live/broadcasts/options')
    return Response.json(options)
  })
  assert.deepEqual(await fetchBroadcastOptions(), options)
})
