import assert from 'node:assert/strict'
import { afterEach, beforeEach, mock, test } from 'node:test'
import { connectLikes } from './likeSocket.js'

const sockets = []
globalThis.window = { location: { origin: 'https://example.test' } }
globalThis.WebSocket = class {
  constructor(url) {
    this.url = String(url)
    sockets.push(this)
  }

  receive(event) { this.onmessage({ data: JSON.stringify(event) }) }
  close() { this.isClosed = true }
}

let connection
let events
beforeEach(() => {
  mock.timers.enable({ apis: ['setTimeout'] })
  sockets.length = 0
  events = []
  connection = connectLikes('clip/1', {
    onReady: (event) => events.push(event),
    onLike: (event) => events.push(event),
  })
})
afterEach(() => {
  connection.close()
  mock.timers.reset()
})

test('공유 숫자와 변경 이벤트를 전달한다', () => {
  const [socket] = sockets
  assert.equal(socket.url, 'wss://example.test/api/live/broadcasts/clip%2F1/likes')
  const ready = { type: 'ready', like_count: 3 }
  const like = { type: 'like', is_liked: true, like_count: 4, client_id: 'player' }
  socket.receive(ready)
  socket.receive(like)
  assert.deepEqual(events, [ready, like])
})

test('최대 30초까지 재접속 간격을 늘리고 ready를 받으면 초기화한다', () => {
  for (const delay of [1000, 2000, 4000, 8000, 16000, 30000, 30000]) {
    const before = sockets.length
    const socket = sockets.at(-1)
    socket.onclose({ code: 1006 })
    mock.timers.tick(delay - 1)
    assert.equal(sockets.length, before)
    mock.timers.tick(1)
    assert.equal(sockets.length, before + 1)
    socket.receive({ type: 'like', like_count: 0 })
  }
  assert.deepEqual(events, [])
  const latest = sockets.at(-1)
  latest.receive({ type: 'ready', like_count: 2 })
  latest.onclose({ code: 1006 })
  mock.timers.tick(1000)
  assert.notEqual(sockets.at(-1), latest)
})

test('1008로 닫힌 연결은 재시도하지 않는다', () => {
  sockets[0].onclose({ code: 1008 })
  mock.timers.tick(60000)
  assert.equal(sockets.length, 1)
})

test('close는 연결을 닫고 이후 이벤트와 예약된 재접속을 무시한다', () => {
  const [socket] = sockets
  socket.onclose({ code: 1006 })
  mock.timers.tick(1000)
  const current = sockets.at(-1)
  connection.close()
  assert.equal(current.isClosed, true)
  current.receive({ type: 'ready', like_count: 1 })
  current.onclose({ code: 1006 })
  assert.deepEqual(events, [])

  connection = connectLikes('2', { onReady() {}, onLike() {} })
  sockets.at(-1).onclose({ code: 1006 })
  connection.close()
  mock.timers.tick(60000)
  assert.equal(sockets.length, 3)
})
