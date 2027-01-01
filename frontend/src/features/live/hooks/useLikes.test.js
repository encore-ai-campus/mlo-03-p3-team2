import assert from 'node:assert/strict'
import { test } from 'node:test'
import { setImmediate } from 'node:timers/promises'
import { createRenderer, ref } from 'vue'

globalThis.window = Object.assign(new EventTarget(), {
  location: { origin: 'http://example.test', hostname: 'example.test' },
})
const { useLikes } = await import('./useLikes.js')
const { useChatMessages } = await import('../../chat/hooks/useChatMessages.js')
const { useSession } = await import('../../auth/hooks/useSession.js')
const { useToast } = await import('../../../shared/hooks/useToast.js')

const renderer = createRenderer({ createComment: () => ({}), insert() {}, remove() {} })

function mount(t, { type = 'live', isEnded = false } = {}) {
  const requests = []
  const sockets = []
  const hasStreamEnded = ref(false)
  let session
  function setAccount(loginId) {
    session = JSON.stringify({
      access_token: loginId, user: { login_id: loginId }, expires_at: Date.now() + 60000,
    })
  }
  setAccount('reader')
  globalThis.sessionStorage = {
    getItem: () => session,
    setItem: (_, value) => { session = value },
    removeItem: () => { session = null },
  }
  t.mock.property(globalThis, 'WebSocket', class {
    constructor(url) {
      this.url = String(url)
      sockets.push(this)
    }
    close() {}
    receive(event) { this.onmessage({ data: JSON.stringify(event) }) }
  })
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    if (url.endsWith('/chat')) return Response.json([])
    return new Promise((resolve) => {
      requests.push({
        url, options,
        respond: (data, status = 200) => resolve(Response.json(data, { status })),
      })
    })
  })
  let player
  const app = renderer.createApp({
    setup() {
      const routeId = type === 'live' ? 'broadcast' : 'asset'
      player = useLikes({ type, isEnded, broadcastRouteKey: 'original', routeId }, () => hasStreamEnded.value)
      if (type === 'live') {
        useChatMessages(routeId, undefined, undefined, isEnded ? undefined : player.onLikes)
      }
      return () => null
    },
  })
  app.mount({})
  t.after(() => {
    app.unmount()
    useSession().logout()
  })
  return { player, requests, sockets, setAccount, hasStreamEnded }
}

test('채팅 접속과 재접속 시 ready의 숫자를 적용하고 하트를 띄우지 않는다', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] })
  const { player, requests, sockets } = mount(t)
  const [socket] = sockets
  assert.equal(socket.url, 'ws://example.test/api/live/broadcasts/broadcast/chat')
  socket.receive({ type: 'ready', like_count: 14 })
  assert.equal(player.likes.value, 14)
  assert.deepEqual(player.hearts.value, [])

  socket.onclose({ code: 1006 })
  t.mock.timers.tick(1000)
  sockets[1].receive({ type: 'ready', like_count: 9 })
  socket.receive({ type: 'like', like_count: 15, client_ids: ['old-connection'] })
  assert.equal(player.likes.value, 9)
  assert.deepEqual(player.hearts.value, [])
  requests[0].respond({ is_liked: false, like_count: 8 })
  await setImmediate()
  assert.equal(player.likes.value, 9)
})

test('다른 화면의 등록만 하트를 띄우고 취소 시에는 숫자만 바꾼다', async (t) => {
  const { player, requests, sockets: [socket] } = mount(t)
  requests[0].respond({ is_liked: false, like_count: 10 })
  await setImmediate()
  socket.receive({ type: 'like', like_count: 12, client_ids: ['first', 'second'] })
  assert.equal(player.likes.value, 12)
  assert.deepEqual(player.hearts.value.map(({ isMine }) => isMine), [false, false])
  socket.receive({ type: 'like', like_count: 8, client_ids: [] })
  assert.equal(player.likes.value, 8)
  assert.equal(player.hearts.value.length, 2)
})

test('늦은 GET과 POST는 실시간 숫자를 유지하고 내 하트는 한 번만 뜬다', async (t) => {
  t.mock.method(globalThis.crypto, 'randomUUID', () => 'this-player')
  const { player, requests, sockets: [socket] } = mount(t)
  assert.equal(requests[0].url, '/api/live/broadcasts/broadcast/likes')
  socket.receive({ type: 'ready', like_count: 4 })
  requests[0].respond({ is_liked: false, like_count: 2 })
  await setImmediate()
  assert.equal(player.likes.value, 4)

  const pending = player.like()
  assert.equal(requests[1].url, requests[0].url)
  assert.equal(requests[1].options.headers['Content-Type'], 'application/json')
  assert.deepEqual(JSON.parse(requests[1].options.body), { client_id: 'this-player' })
  socket.receive({ type: 'like', like_count: 6, client_ids: ['this-player', 'other'] })
  assert.deepEqual(player.hearts.value.map(({ isMine }) => isMine), [false])
  requests[1].respond({ is_liked: true, like_count: 5 })
  await pending
  assert.equal(player.likes.value, 6)
  assert.equal(player.isLiked.value, true)
  assert.deepEqual(player.hearts.value.map(({ isMine }) => isMine), [false, true])
})

test('잘못된 좋아요 값을 무시하고 내 하트를 포함해 최대 36개까지 띄운다', async (t) => {
  t.mock.property(globalThis.crypto, 'randomUUID', undefined)
  const { player, requests, sockets: [socket] } = mount(t)
  requests[0].respond({ is_liked: false, like_count: 2 })
  await setImmediate()
  for (const count of [undefined, null, -1, 2.5, '3']) {
    socket.receive({ type: 'like', like_count: count, client_ids: ['other'] })
  }
  assert.equal(player.likes.value, 2)
  socket.receive({ type: 'like', like_count: 3, client_ids: 'other' })
  socket.receive({ type: 'like', like_count: 4, client_ids: [null, '', 4, 'a'.repeat(65)] })
  assert.deepEqual(player.hearts.value, [])

  const pending = player.like()
  const { client_id } = JSON.parse(requests[1].options.body)
  assert.ok(client_id.length > 0 && client_id.length <= 64)
  requests[1].respond({ is_liked: true, like_count: 5 })
  await pending
  socket.receive({
    type: 'like', like_count: 42, client_ids: Array.from({ length: 40 }, (_, i) => `other-${i}`),
  })
  assert.equal(player.likes.value, 42)
  assert.equal(player.hearts.value.length, 36)
  assert.equal(player.hearts.value.filter(({ isMine }) => isMine).length, 1)
})

test('계정이 바뀌면 실시간 숫자를 유지하고 새 계정 상태를 읽기 전에는 요청을 보내지 않는다', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] })
  const { player, requests, sockets: [socket], setAccount } = mount(t)
  const firstSync = useSession().syncSession()
  socket.receive({ type: 'ready', like_count: 9 })
  requests[0].respond({ is_liked: false, like_count: 4 })
  requests[1].respond({ is_liked: true, like_count: 4 })
  requests[2].respond({ login_id: 'reader' })
  await firstSync
  assert.equal(player.likes.value, 9)
  assert.equal(player.isLiked.value, true)

  setAccount('other')
  const nextSync = useSession().syncSession()
  assert.equal(player.likes.value, 9)
  assert.equal(player.isLiked.value, false)
  await player.like()
  assert.equal(requests.length, 5)
  requests[3].respond(null, 503)
  requests[4].respond({ login_id: 'other' })
  await nextSync
  await player.like()
  assert.equal(requests.length, 5)
  assert.match(useToast().toast.message, /상태를 불러오지 못했어요/)
})

for (const [label, type, kind] of [
  ['숏클립', 'clip', 'clips'],
  ['다시보기', 'replay', 'replays'],
]) {
  test(`${label} 좋아요는 영상 키로 조회하고 본문 없는 POST로 등록·취소한다`, async (t) => {
    const { player, requests, sockets } = mount(t, { type, isEnded: type === 'replay' })
    assert.equal(sockets.length, 0)
    assert.equal(player.isLikeDisabled.value, false)
    assert.equal(requests[0].url, `/api/video/${kind}/asset/likes`)
    assert.equal(requests[0].options.method, 'GET')
    requests[0].respond({ is_liked: false, like_count: 2 })
    await setImmediate()
    player.onLikes({ type: 'like', like_count: 20, client_ids: ['other'] })
    assert.equal(player.likes.value, 2)
    assert.deepEqual(player.hearts.value, [])

    for (const isLiked of [true, false]) {
      const pending = player.like()
      const { url, options, respond } = requests.at(-1)
      assert.equal(url, requests[0].url)
      assert.equal(options.method, 'POST')
      assert.deepEqual(options.headers, { Authorization: 'Bearer reader' })
      assert.equal(options.body, undefined)
      const count = isLiked ? 3 : 2
      respond({ is_liked: isLiked, like_count: count })
      await pending
      assert.equal(player.likes.value, count)
      assert.equal(player.isLiked.value, isLiked)
      assert.deepEqual(player.hearts.value.map(({ isMine }) => isMine), [true])
    }
  })
}

test('영상 좋아요가 429를 받으면 숫자와 상태를 유지하고 안내한다', async (t) => {
  const { player, requests } = mount(t, { type: 'clip' })
  requests[0].respond({ is_liked: true, like_count: 2 })
  await setImmediate()
  const pending = player.like()
  requests[1].respond({ is_liked: false, like_count: 1 }, 429)
  await pending
  assert.equal(player.likes.value, 2)
  assert.equal(player.isLiked.value, true)
  assert.deepEqual(player.hearts.value, [])
  assert.equal(useToast().toast.message, '잠시 후 다시 눌러 주세요.')
})

for (const isEnded of [true, false]) {
  test(isEnded ? '이미 종료된 라이브의 좋아요를 막는다' : '시청 중 종료된 라이브의 좋아요를 막는다', async (t) => {
    const { player, requests, hasStreamEnded } = mount(t, { isEnded })
    assert.equal(player.isLikeDisabled.value, isEnded)
    requests[0].respond({ is_liked: false, like_count: 2 })
    await setImmediate()

    if (!isEnded) hasStreamEnded.value = true
    assert.equal(player.isLikeDisabled.value, true)
    await player.like()
    assert.equal(requests.length, 1)
    assert.equal(player.likes.value, 2)
    assert.deepEqual(player.hearts.value, [])
    assert.equal(useToast().toast.message, '방송이 끝나 좋아요를 누를 수 없어요.')
  })
}
