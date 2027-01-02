import assert from 'node:assert/strict'
import { test } from 'node:test'
import { toggleBroadcastLike } from '../api/liveBroadcasts.js'
import { fetchVideoClips } from '../api/videoAssets.js'
import {
  bannerItems, broadcasts, catalogState, categories, keywords, loadCategories, loadKeywords,
  loadLiveBroadcasts, loadClips, loadMoreClips, loadReplays, loadMoreReplays,
  loadReplayProduct, normalizeLive, replayProducts, resolveBroadcastByRoute,
} from './broadcastCatalog.js'

const product = { id: 12, name: '사과', sale_price: 0, list_price: 1000, stock_qty: 3 }
const live = {
  id: 8, route_key: 'fruit', started_at: '2026-01-01T01:00:00Z',
  channel: { name: '과일 농장' }, products: [product, { ...product, id: 10, name: '배' }],
  notice_text: '무료 배송', like_count: 7,
}

test('전체 카테고리를 한 번만 표시하고 인기 검색어를 조회한다', async (t) => {
  t.mock.method(globalThis, 'fetch', async (path) => Response.json(
    path === '/api/categories'
      ? [{ code: 'all' }, { id: 2, code: 'food', icon_emoji: '🍎' }]
      : [{ keyword: '과일' }],
  ))
  await loadCategories()
  await loadKeywords()
  assert.deepEqual(categories.map((c) => c.code), ['all', 'food'])
  assert.equal(categories[1].icon, '🍎')
  assert.deepEqual(keywords, ['과일'])
})

test('첫 라이브 조회 전에는 배너를 비우고 실패하거나 방송이 없으면 최근 다시보기 5개를 쓴다', async (t) => {
  let isFailed = true
  Object.assign(catalogState.live, { isReady: false, error: '' })
  broadcasts.live = []
  const items = Array.from({ length: 6 }, (_, id) => ({
    id, route_key: String(id), asset_type: 'replay',
  }))
  t.mock.method(globalThis, 'fetch', async (path) => {
    if (path.includes('/replays')) return Response.json({ items })
    if (isFailed) return new Response(null, { status: 503 })
    return Response.json({ items: [] })
  })
  await loadReplays()
  assert.deepEqual(bannerItems(), [])
  await loadLiveBroadcasts()
  assert.ok(catalogState.live.error)
  isFailed = false
  assert.deepEqual(bannerItems(), broadcasts.replay.slice(0, 5))
  await loadLiveBroadcasts()
  assert.equal(catalogState.live.error, '')
  assert.deepEqual(bannerItems(), broadcasts.replay.slice(0, 5))
})

test('첫 라이브 조회 전에는 지난번 방송 유무대로 라이브 영역을 보이거나 숨긴다', async (t) => {
  const saved = new Map()
  const original = Object.getOwnPropertyDescriptor(globalThis, 'localStorage')
  const storage = {
    getItem: (key) => saved.get(key) ?? null,
    setItem: (key, value) => saved.set(key, String(value)),
  }
  Object.defineProperty(globalThis, 'localStorage', { value: storage, configurable: true })
  t.after(() => {
    if (original) Object.defineProperty(globalThis, 'localStorage', original)
    else delete globalThis.localStorage
  })
  let items = [live]
  t.mock.method(globalThis, 'fetch', async () => Response.json({ items }))

  const first = await import('./broadcastCatalog.js?visit=1')
  assert.equal(first.hideLive.value, true)
  await first.loadLiveBroadcasts()
  assert.equal(first.hideLive.value, false)

  const second = await import('./broadcastCatalog.js?visit=2')
  assert.equal(second.hideLive.value, false)
  items = []
  await second.loadLiveBroadcasts()
  assert.equal(second.hideLive.value, true)

  const third = await import('./broadcastCatalog.js?visit=3')
  assert.equal(third.hideLive.value, true)
})

test('다시보기 배너 상품은 실패해도 한 번만 조회하고 목록에 넣지 않는다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async (path) => {
    if (path.includes('/replays')) return Response.json({ items: [
      { id: 1, route_key: 'a', asset_type: 'replay', broadcast_key: 'fruit' },
      { id: 2, route_key: 'b', asset_type: 'replay', broadcast_key: 'missing' },
      { id: 3, route_key: 'c', asset_type: 'replay', broadcast_key: 'empty' },
    ] })
    if (path === '/api/live/broadcasts/fruit') return Response.json(live)
    if (path === '/api/live/broadcasts/empty') return Response.json({ route_key: 'empty', products: [] })
    return new Response(null, { status: 503 })
  })
  await loadReplays()
  const items = broadcasts.replay
  assert.equal(fetch.mock.callCount(), 1)
  await Promise.all([...items, ...items].map(loadReplayProduct))
  await Promise.all(items.map(loadReplayProduct))
  assert.equal(fetch.mock.callCount(), 4)
  assert.equal(replayProducts.get('a').price, 0)
  assert.equal(replayProducts.get('b'), null)
  assert.equal(replayProducts.get('c'), null)
  assert.ok(items.every(item => !item.products.length))
})

test('진행 중인 스튜디오만 남기고 상시 방송의 직접 재생 정보는 유지한다', async (t) => {
  const loop = { id: 9, route_key: 'loop', video_url: '/media/live-loops/a.mp4',
    representative_product: product, is_featured: true }
  t.mock.method(globalThis, 'fetch', async () => Response.json({
    items: [live, { ...live, ended_at: live.started_at }, loop, { id: 10 }],
  }))
  await loadLiveBroadcasts()
  const [studio] = broadcasts.live
  assert.equal(broadcasts.live.length, 1)
  assert.equal(studio.isStudio, true)
  const item = normalizeLive(loop)
  assert.equal(item.featured, true)
  assert.equal(item.video, null)
  assert.equal(item.loopVideo, loop.video_url)
  assert.equal(item.products[0].price, 0)
})

test('배너는 송출 중인 방송을 추천, 최근 시작 순으로 앞에 두고 5개까지만 보여준다', async (t) => {
  const studio = (id, hour, featured = false) => ({
    id, route_key: String(id), started_at: `2026-01-01T0${hour}:00:00Z`, is_featured: featured,
  })
  const loop = (id, featured) => ({
    ...studio(id, 9, featured), video_url: '/media/live-loops/a.mp4',
  })
  broadcasts.replay = [{ type: 'replay' }]
  let items = [loop(1, true), loop(2, false), studio(3, 1), studio(4, 3), studio(5, 2, true)]
  t.mock.method(globalThis, 'fetch', async () => Response.json({ items }))
  broadcasts.replay = []
  await loadLiveBroadcasts()
  assert.deepEqual(bannerItems().map(({ dbId }) => dbId), [5, 4, 3])
  broadcasts.replay = [{ dbId: 20 }, { dbId: 21 }]
  assert.deepEqual(bannerItems().map(({ dbId }) => dbId), [5, 4, 3, 20])

  items = [...items, studio(6, 4), studio(7, 5), studio(8, 6)]
  await loadLiveBroadcasts()
  assert.deepEqual(bannerItems().map(({ dbId }) => dbId), [5, 8, 7, 6, 4])
})

test('라이브 시작 중에는 최근 다시보기 5개를 유지하고, 끝나면 라이브 뒤를 다시보기로 채운다', () => {
  broadcasts.live = [normalizeLive(live)]
  broadcasts.replay = Array.from({ length: 6 }, (_, id) => ({ id, type: 'replay' }))
  catalogState.live.isStarting = true
  assert.deepEqual(bannerItems(), broadcasts.replay.slice(0, 5))
  catalogState.live.isStarting = false
  assert.deepEqual(bannerItems(), [...broadcasts.live, ...broadcasts.replay.slice(0, 3)])
  catalogState.live.isStarting = true
  broadcasts.replay = []
  assert.deepEqual(bannerItems(), broadcasts.live)
  catalogState.live.isStarting = false
})

test('클립 기본 조회는 무작위 정렬 없이 12개를 요청한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ items: [] }))
  await fetchVideoClips()
  assert.equal(fetch.mock.calls[0].arguments[0], '/api/video/clips?after_id=0&limit=12')
})

for (const [type, first, more] of [
  ['clip', loadClips, loadMoreClips], ['replay', loadReplays, loadMoreReplays],
]) {
  test(`${type} 커서를 따라 다음 페이지만 추가한다`, async (t) => {
    const fetch = t.mock.method(globalThis, 'fetch', async (path) => {
      const id = path.includes('after_id=0') ? 5 : 8
      const items = [{ id, route_key: String(id), asset_type: type, category_id: 2 }]
      if (type === 'clip' && id === 8) {
        items.push({ ...items[0], id: 9, route_key: '5' }, { ...items[0], id: 10 })
      }
      return Response.json({
        items,
        next_after_id: id === 5 ? 5 : null,
      })
    })
    await first()
    await more()
    await more()
    assert.deepEqual(broadcasts[type].map((item) => item.id), ['v-5', 'v-8'])
    assert.equal(fetch.mock.callCount(), 2)
    const suffix = type === 'clip' ? '&shuffle=true' : ''
    assert.deepEqual(fetch.mock.calls.map((call) => call.arguments[0]), [
      `/api/video/${type}s?after_id=0&limit=10${suffix}`,
      `/api/video/${type}s?after_id=5&limit=10${suffix}`,
    ])
  })

  test(`${type} 목록은 broadcast_key가 없거나 null이면 유형별 기본값을 사용한다`, async (t) => {
    const items = [
      { broadcast_key: 'fruit' },
      {},
      { broadcast_key: null },
    ].map((keys, index) => ({ id: index + 1, route_key: index + 1, asset_type: type, ...keys }))
    t.mock.method(globalThis, 'fetch', async () => Response.json({ items }))
    await first()
    assert.deepEqual(broadcasts[type].map((item) => item.broadcastRouteKey), [
      'fruit', type === 'replay' ? '2' : null, type === 'replay' ? '3' : null,
    ])
  })

  test(`${type} 직접 진입 시 broadcast_key로 원본 방송의 상품, 공지, 좋아요를 연결한다`, async (t) => {
    const asset = {
      id: 9, route_key: 'asset', asset_type: type, broadcast_key: 'fruit',
    }
    const fetch = t.mock.method(globalThis, 'fetch', async (path) => {
      if (path === '/api/live/broadcasts/fruit') return Response.json(live)
      if (path === `/api/video/${type}s/asset`) return Response.json(asset)
      return new Response(null, { status: 404 })
    })
    const item = await resolveBroadcastByRoute('asset')
    assert.equal(fetch.mock.callCount(), type === 'clip' ? 3 : 4)
    assert.equal(item.routeId, 'asset')
    assert.equal(item.broadcastRouteKey, 'fruit')
    assert.equal(item.products[0].stock, 3)
    assert.deepEqual(item.products.map(({ id }) => id), [12, 10])
    assert.equal(Object.hasOwn(item, 'channel'), false)
    assert.equal(item.notice, live.notice_text)
    assert.equal(item.likes, 7)
  })
}

test('카테고리를 바꾸면 이전 숏클립 응답을 버리고 다음 페이지도 같은 카테고리로 조회한다', async (t) => {
  const clip = (id) => ({ id, route_key: String(id), asset_type: 'clip' })
  const fetch = t.mock.method(globalThis, 'fetch', async (path) => Response.json({
    items: [clip(path.includes('category_id=3') ? 3 : 1)], next_after_id: 7,
  }))
  await Promise.all([loadClips(), loadClips(3)])
  assert.deepEqual(broadcasts.clip.map((item) => item.id), ['v-3'])
  assert.equal(catalogState.clip.isLoading, false)
  await loadMoreClips()
  assert.equal(fetch.mock.calls[2].arguments[0],
    '/api/video/clips?after_id=7&limit=10&shuffle=true&category_id=3')
})

test('라이브 상세는 바로 반환하고 좋아요에 인증 토큰을 보낸다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(live))
  const item = await resolveBroadcastByRoute('fruit')
  assert.equal(item.dbId, 8)
  assert.deepEqual(item.products.map(({ id }) => id), [12, 10])
  assert.equal(Object.hasOwn(item, 'channel'), false)
  await toggleBroadcastLike(item.routeId, 'token')
  const [path, options] = fetch.mock.calls[1].arguments
  assert.equal(path, '/api/live/broadcasts/fruit/likes')
  assert.equal(options.method, 'POST')
  assert.equal(options.headers.Authorization, 'Bearer token')
})

test('종료된 라이브는 다시보기가 있으면 재생하고 없으면 종료 화면을 보여준다', async (t) => {
  const ended = { ...live, broadcast_type: 'live', ended_at: '2026-01-01T02:00:00Z' }
  const asset = { id: 9, route_key: 'fruit', asset_type: 'replay', video_url: '/a.mp4', broadcast_id: 8 }
  let replay = asset
  t.mock.method(globalThis, 'fetch', async (path) => {
    if (path === '/api/live/broadcasts/fruit') return Response.json(ended)
    if (path === '/api/video/replays/fruit' && replay) return Response.json(replay)
    return new Response(null, { status: 404 })
  })
  const item = await resolveBroadcastByRoute('fruit')
  assert.equal(item.type, 'replay')
  assert.equal(item.video, '/a.mp4')
  assert.equal(Object.hasOwn(item, 'channel'), false)
  assert.equal(item.broadcastRouteKey, 'fruit')
  assert.deepEqual(item.products.map(({ id }) => id), [product.id, 10])

  replay = null
  const endedItem = await resolveBroadcastByRoute('fruit')
  assert.equal(endedItem.type, 'live')
  assert.equal(endedItem.isEnded, true)
})

test('서버 오류는 빈 목록이나 다른 영상으로 대체하지 않는다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: 503 }))
  await loadClips()
  assert.ok(catalogState.clip.error)
  assert.equal(catalogState.clip.isLoading, false)
  await assert.rejects(resolveBroadcastByRoute('fruit'))
  assert.equal(fetch.mock.callCount(), 2)
})
