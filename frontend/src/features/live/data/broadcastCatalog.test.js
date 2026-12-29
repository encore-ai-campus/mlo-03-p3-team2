import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  appendTempShorts, applyLiveBroadcasts, applyTempShorts, broadcasts, channelOf, findBroadcast,
  findBroadcastByRoute, loadLiveBroadcasts, loadMoreTempShorts, loadTempShorts, tempShortsState,
} from './broadcastCatalog.js'

test('경로 번호와 기존 ID로 같은 방송을 찾는다', () => {
  assert.equal(findBroadcastByRoute('101'), findBroadcast('l1'))
  assert.equal(findBroadcastByRoute(402).type, 'replay')
  assert.equal(findBroadcastByRoute('201'), undefined)
  assert.equal(findBroadcastByRoute('999'), undefined)
  for (const [type, items] of Object.entries(broadcasts)) {
    assert.ok(items.length > 0)
    assert.ok(items.every((item) => item.type === type))
  }
})
test('쇼츠가 없거나 썸네일이 빠지면 기존 값을 유지한다', () => {
  const clips = [{ cover: 1 }, { cover: 2 }, { cover: 3, video: '/demo.mp4' }]
  applyTempShorts(clips, [])
  assert.deepEqual(clips, [{ cover: 1 }, { cover: 2 }, { cover: 3, video: '/demo.mp4' }])
  applyTempShorts(clips, [
    { video_url: '/1.mp4', thumbnail_url: '/1.jpg' },
    { video_url: '/2.mp4', thumbnail_url: null },
  ])
  assert.deepEqual(clips, [
    { cover: '/1.jpg', video: '/1.mp4' },
    { cover: 2, video: '/2.mp4' },
    { cover: 3, video: '/demo.mp4' },
  ])
})

test('쇼츠 메타데이터가 있으면 제목·설명·채널·길이·지표·상품·공지를 함께 반영한다', () => {
  const clips = [{
    cover: 1,
    category: 'beauty',
    channel: 'glowlab',
    title: '기존 제목',
    sec: 38,
    views: 100,
    likes: 10,
    products: [{ name: '기존 상품', price: 38000, emoji: '🧴', stock: 100, img: 999 }],
  }]
  applyTempShorts(clips, [{
    video_url: '/1.mp4',
    thumbnail_url: '/1.jpg',
    title: '소고기·스테이크 · steak grill',
    description: '#steak #grill #meat',
    category: '소고기·스테이크',
    channel_name: 'XiaosKitchen',
    duration_sec: 20,
    views: 165087,
    likes: 496,
    notice: '오늘 방송 한정 무료배송!',
    product_name: '프리미엄 스테이크 500g',
    product_price: 39900,
    product_stock: 42,
    product_emoji: '🥩',
  }])
  assert.deepEqual(clips, [{
    cover: '/1.jpg',
    video: '/1.mp4',
    category: 'food',
    channel: 'glowlab',
    channelName: 'XiaosKitchen',
    title: '소고기·스테이크 · steak grill',
    description: '#steak #grill #meat',
    categoryLabel: '소고기·스테이크',
    notice: '오늘 방송 한정 무료배송!',
    sec: 20,
    views: 165087,
    likes: 496,
    products: [{
      name: '프리미엄 스테이크 500g',
      price: 39900,
      stock: 42,
      emoji: '🥩',
      image_url: '/1.jpg',
      img: '/1.jpg',
    }],
  }])
  assert.equal(channelOf(clips[0]).name, 'XiaosKitchen')
})

test('쇼츠 요청이 실패하면 다음 방문에 다시 요청한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: 503 }))
  const pending = loadTempShorts()
  assert.equal(tempShortsState.isLoading, true)
  await pending
  assert.equal(tempShortsState.isLoading, false)
  assert.equal(tempShortsState.isLoaded, false)
  await loadTempShorts()
  assert.equal(fetch.mock.callCount(), 2)
})

test('홈과 클립 상세가 한 번 요청한 쇼츠를 공유하고 loadMoreTempShorts로 다음 10개를 이어 붙인다', async (t) => {
  const initialCount = broadcasts.clip.length
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json([
    { video_url: '/round-1.mp4' },
  ]))
  await Promise.all([loadTempShorts(), loadTempShorts()])
  assert.equal(tempShortsState.isLoading, false)
  assert.equal(tempShortsState.isLoaded, true)
  await loadTempShorts()
  assert.equal(fetch.mock.callCount(), 1)
  assert.equal(findBroadcastByRoute('301').video, '/round-1.mp4')

  const nextBatch = Array.from({ length: 10 }, (_, idx) => ({
    video_url: `/next-${idx + 1}.mp4`,
    title: `다음 쇼츠 ${idx + 1}`,
  }))
  fetch.mock.mockImplementationOnce(async () => Response.json(nextBatch))
  const added = await loadMoreTempShorts(10)
  assert.equal(added.length, 10)
  assert.equal(broadcasts.clip.length, initialCount + 10)
  assert.equal(findBroadcastByRoute(String(added[0].routeId)).video, '/next-1.mp4')
  assert.equal(findBroadcastByRoute(String(added[0].routeId)).title, '다음 쇼츠 1')
  const [nextPath] = fetch.mock.calls[1].arguments
  assert.equal(nextPath, '/api/temp/shorts?shuffle=true&limit=10')
})

test('appendTempShorts는 기존 클립을 유지하면서 새 routeId로 쇼츠를 추가한다', () => {
  const clips = [{ id: 'c1', routeId: 301, type: 'clip', title: '기존', products: [{ name: '상품', price: 1000 }] }]
  const added = appendTempShorts(clips, [{ video_url: '/a.mp4', title: '추가1' }])
  assert.equal(clips.length, 2)
  assert.equal(added[0].routeId, 302)
  assert.equal(added[0].video, '/a.mp4')
  assert.equal(added[0].title, '추가1')
})

test('송출 중인 방송만 최근에 시작한 순서로 목업 앞에 둔다', () => {
  const demos = [...broadcasts.live]
  const live = (key, startedAt, endedAt = null) => ({
    route_key: key, title: `방송 ${key}`, channel: { name: '글로우랩' }, started_at: startedAt, ended_at: endedAt,
  })
  applyLiveBroadcasts([
    live('old', '2026-12-29T01:00:00Z'),
    live('waiting', null),
    live('new', '2026-12-29T02:00:00Z'),
    live('ended', '2026-12-29T01:00:00Z', '2026-12-29T03:00:00Z'),
  ])
  assert.deepEqual(broadcasts.live.slice(0, 2).map(({ routeId }) => routeId), ['new', 'old'])
  assert.deepEqual(broadcasts.live.slice(2), demos)
  assert.equal(channelOf(findBroadcastByRoute('new')).name, '글로우랩')
  assert.equal(findBroadcastByRoute('waiting'), undefined)
  assert.equal(findBroadcastByRoute('ended'), undefined)

  applyLiveBroadcasts([])
  assert.deepEqual(broadcasts.live, demos)
})

test('라이브 조회가 실패하면 이전 목록을 유지한다', async (t) => {
  t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: 503 }))
  const before = [...broadcasts.live]
  await assert.rejects(loadLiveBroadcasts())
  assert.deepEqual(broadcasts.live, before)
})

test('상시 라이브는 다시보기와 다른 폴더의 영상을 쓴다', () => {
  for (const id of [115, 116, 117]) {
    const item = findBroadcastByRoute(id)
    assert.equal(item.type, 'live')
    assert.match(item.loopVideo, /^\/media\/live-loops\/[\w-]+\.mp4$/)
    assert.equal(item.video, undefined)
  }
})
