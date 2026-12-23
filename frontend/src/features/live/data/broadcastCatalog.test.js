import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  applyLiveBroadcasts, applyTempShorts, broadcasts, channelOf, findBroadcast, findBroadcastByRoute, loadLiveBroadcasts, loadTempShorts,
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
  await loadTempShorts()
  await loadTempShorts()
  assert.equal(fetch.mock.callCount(), 2)
})

test('홈과 클립 상세가 한 번 요청한 쇼츠를 공유한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json([
    { video_url: '/1.mp4' },
  ]))
  await Promise.all([loadTempShorts(), loadTempShorts()])
  await loadTempShorts()
  assert.equal(fetch.mock.callCount(), 1)
  assert.equal(findBroadcastByRoute('301').video, '/1.mp4')
})

test('새 라이브를 목업 앞에 두고 끝난 라이브는 뺀다', () => {
  const demos = [...broadcasts.live]
  const live = (id, title) => ({
    id, title, started_at: new Date().toISOString(), viewer_count: 0,
  })
  applyLiveBroadcasts([live(2, '두 번째'), live(1, '첫 번째')])
  assert.deepEqual(broadcasts.live.slice(0, 2).map(({ routeId }) => routeId), [2, 1])
  assert.deepEqual(broadcasts.live.slice(2), demos)
  assert.equal(findBroadcastByRoute('1').title, '첫 번째')
  assert.equal(channelOf(findBroadcastByRoute('1')).name, 'Enshora')

  applyLiveBroadcasts([live(2, '두 번째')])
  assert.equal(findBroadcastByRoute('1'), undefined)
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
