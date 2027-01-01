import assert from 'node:assert/strict'
import { test } from 'node:test'
import { setImmediate } from 'node:timers/promises'
import { createRenderer } from 'vue'

globalThis.window = Object.assign(new EventTarget(), {
  location: { origin: 'http://example.test', hostname: 'example.test' },
})
const { useLikes } = await import('./useLikes.js')
const { useSession } = await import('../../auth/hooks/useSession.js')
const { useToast } = await import('../../../shared/hooks/useToast.js')

const renderer = createRenderer({ createComment: () => ({}), insert() {}, remove() {} })

function mount(t, { withSocket = true } = {}) {
  const requests = []
  const sockets = []
  let session = JSON.stringify({
    access_token: 'token', user: { login_id: 'reader' }, expires_at: Date.now() + 60000,
  })
  globalThis.sessionStorage = {
    getItem: () => session,
    setItem: (_, value) => { session = value },
    removeItem: () => { session = null },
  }
  t.mock.property(globalThis, 'WebSocket', withSocket ? class {
    constructor(url) { this.url = String(url); sockets.push(this) }
    close() { this.isClosed = true }
    receive(event) { this.onmessage({ data: JSON.stringify(event) }) }
  } : undefined)
  t.mock.method(globalThis, 'fetch', (url, options) => new Promise((resolve) => {
    requests.push({ url, options, respond: (data, status = 200) => resolve(Response.json(data, { status })) })
  }))
  let player
  const app = renderer.createApp({
    setup() {
      player = useLikes({ broadcastRouteKey: '101', routeId: '301' })
      return () => null
    },
  })
  app.mount({})
  t.after(() => app.unmount())
  return { player, requests, sockets }
}

test('늦은 GET과 POST는 소켓 숫자를 덮지 않고 내 하트는 한 번만 뜬다', async (t) => {
  t.mock.method(globalThis.crypto, 'randomUUID', () => 'this-player')
  const { player, requests, sockets: [socket] } = mount(t)
  assert.equal(socket.url, 'ws://example.test/api/live/broadcasts/101/likes')
  socket.receive({ type: 'ready', like_count: 4 })
  requests[0].respond({ is_liked: true, like_count: 2 })
  await setImmediate()
  assert.equal(player.likes.value, 4)
  assert.equal(player.isLiked.value, true)

  const pending = player.like()
  assert.equal(JSON.parse(requests[1].options.body).client_id, 'this-player')
  socket.receive({ type: 'like', client_id: 'this-player', is_liked: true, like_count: 5 })
  assert.deepEqual(player.hearts.value, [])
  socket.receive({ type: 'like', client_id: null, is_liked: true, like_count: 6 })
  socket.receive({ type: 'like', client_id: 'other', is_liked: false, like_count: 5 })
  socket.receive({ type: 'like', client_id: 'other', is_liked: true, like_count: 6 })
  requests[1].respond({ is_liked: true, like_count: 5 })
  await pending
  assert.equal(player.likes.value, 6)
  assert.deepEqual(player.hearts.value.map(({ isMine }) => isMine), [false, false, true])
})

test('계정이 바뀌어도 숫자를 보존하고 계정 상태 조회 실패 시 누르지 않는다', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] })
  const { player, requests, sockets } = mount(t)
  const [socket] = sockets
  socket.receive({ type: 'ready', like_count: 9 })
  requests[0].respond(null, 503)
  await setImmediate()
  await player.like()
  assert.equal(requests.length, 1)
  assert.match(useToast().toast.message, /상태를 불러오지 못했어요/)

  const syncing = useSession().syncSession()
  assert.equal(player.likes.value, 9)
  requests[1].respond({ is_liked: true, like_count: 9 })
  requests[2].respond({ login_id: 'reader' })
  await syncing
  useSession().logout()
  assert.equal(player.likes.value, 9)
  assert.equal(player.isLiked.value, false)

  window.dispatchEvent(new Event('pagehide'))
  assert.equal(socket.isClosed, true)
  window.dispatchEvent(Object.assign(new Event('pageshow'), { persisted: true }))
  sockets[1].receive({ type: 'ready', like_count: 10 })
  assert.equal(player.likes.value, 10)
})

test('소켓과 randomUUID 없이도 HTTP 좋아요 숫자를 갱신한다', async (t) => {
  t.mock.property(globalThis.crypto, 'randomUUID', undefined)
  const { player, requests } = mount(t, { withSocket: false })
  requests[0].respond({ is_liked: false, like_count: 2 })
  await setImmediate()
  const pending = player.like()
  const { client_id } = JSON.parse(requests[1].options.body)
  assert.ok(client_id.length > 0 && client_id.length <= 64)
  requests[1].respond({ is_liked: true, like_count: 3 })
  await pending
  assert.equal(player.likes.value, 3)
  assert.equal(player.isLiked.value, true)
  assert.equal(player.hearts.value[0].isMine, true)
})
