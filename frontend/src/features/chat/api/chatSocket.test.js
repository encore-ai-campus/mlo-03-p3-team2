import assert from 'node:assert/strict'
import { afterEach, beforeEach, mock, test } from 'node:test'
import { connectChat } from './chatSocket.js'

const sockets = []
let storedSession = null

class FakeWebSocket {
  static OPEN = 1
  readyState = 1
  sent = []
  isClosed = false

  constructor(url) {
    this.url = String(url)
    sockets.push(this)
  }

  send(data) { this.sent.push(JSON.parse(data)) }
  close() { this.isClosed = true }
  receive(event) { this.onmessage({ data: JSON.stringify(event) }) }
}

globalThis.WebSocket = FakeWebSocket
globalThis.window = Object.assign(new EventTarget(), {
  location: { origin: 'https://example.test' },
})
globalThis.sessionStorage = { getItem: () => storedSession, removeItem() { storedSession = null } }

let statuses
let messages
let chat

beforeEach(() => {
  mock.timers.enable({ apis: ['setTimeout'] })
  sockets.length = 0
  statuses = []
  messages = []
  storedSession = null
  chat = connectChat('101', {
    onStatus: (...status) => statuses.push(status),
    onMessage: (message) => messages.push(message.body),
  })
})
afterEach(() => {
  chat.close()
  mock.timers.reset()
})

test('준비된 뒤에만 메시지를 보내고 받은 메시지를 전달한다', () => {
  const [socket] = sockets
  assert.equal(socket.url, 'wss://example.test/api/live/broadcasts/101/chat')
  assert.equal(chat.send('안녕'), false)
  socket.onopen()
  socket.receive({ type: 'ready', can_send: true })
  assert.equal(chat.send('안녕'), true)
  assert.deepEqual(socket.sent, [{ access_token: null, is_viewer: true }, { body: '안녕' }])
  socket.receive({ type: 'message', body: '반가워요' })
  assert.deepEqual(messages, ['반가워요'])
})

test('읽기 전용은 세션이 있어도 토큰 없이 접속하고 공지를 전달한다', () => {
  storedSession = JSON.stringify({
    access_token: 'admin', user: { login_id: 'admin' }, expires_at: Date.now() + 60000,
  })
  const notices = []
  const admin = connectChat('101', {
    onStatus() {}, onMessage() {}, onNotice: (body) => notices.push(body),
  }, { isReadOnly: true })
  const socket = sockets.at(-1)
  socket.onopen()
  assert.deepEqual(socket.sent, [{ access_token: null, is_viewer: false }])
  socket.receive({ type: 'ready', can_send: false, notice: '현재 공지' })
  socket.receive({ type: 'notice', body: '새 공지' })
  socket.receive({ type: 'notice', body: null })
  assert.deepEqual(notices, ['현재 공지', '새 공지', null])
  admin.close()
})

test('방송 상품 변경을 전달한다', () => {
  const onProducts = mock.fn()
  const viewer = connectChat('101', { onStatus() {}, onMessage() {}, onProducts })
  const products = [{ id: 3, sale_price: 900 }]
  sockets.at(-1).receive({ type: 'products', products })
  sockets.at(-1).receive({ type: 'products', products: [] })
  assert.deepEqual(onProducts.mock.calls.map((call) => call.arguments[0]), [products, []])
  viewer.close()
})

test('방송 종료를 전달한다', () => {
  const onEnded = mock.fn()
  const viewer = connectChat('101', { onStatus() {}, onMessage() {}, onEnded })
  sockets.at(-1).receive({ type: 'ended' })
  assert.equal(onEnded.mock.callCount(), 1)
  viewer.close()
})

test('시청자 수가 바뀌면 전달한다', () => {
  const counts = []
  const viewer = connectChat('101', {
    onStatus() {}, onMessage() {}, onViewers: (count) => counts.push(count),
  })
  sockets.at(-1).receive({ type: 'viewers', count: 2 })
  assert.deepEqual(counts, [2])
  viewer.close()
})

test('연결이 끊기면 간격을 늘려 다시 연결한다', () => {
  sockets[0].onclose({ code: 1006 })
  mock.timers.tick(1000)
  assert.equal(sockets.length, 2)
  sockets[1].onclose({ code: 1006 })
  mock.timers.tick(1999)
  assert.equal(sockets.length, 2)
  mock.timers.tick(1)
  assert.equal(sockets.length, 3)
})

test('허용되지 않은 방송이거나 화면을 떠났으면 다시 연결하지 않는다', () => {
  sockets[0].onclose({ code: 1008 })
  mock.timers.tick(60000)
  assert.equal(sockets.length, 1)
  assert.equal(statuses.at(-1)[0], '이 방송의 채팅을 사용할 수 없어요')

  const other = connectChat('102', { onStatus() {}, onMessage() {} })
  sockets[1].onclose({ code: 1006 })
  other.close()
  mock.timers.tick(60000)
  window.dispatchEvent(Object.assign(new Event('storage'), { key: null }))
  assert.equal(sockets.filter(({ url }) => url.includes('/102/')).length, 1)
})
