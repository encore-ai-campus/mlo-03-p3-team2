import assert from 'node:assert/strict'
import { test } from 'node:test'
import { setImmediate } from 'node:timers/promises'
import { createRenderer } from 'vue'
import { retryDelay, useLiveStream } from './useLiveStream.js'

test('재시도 기본 간격은 2.5초, 5초, 10초로 늘고 이후 10초를 유지한다', () => {
  const delays = [0, 1, 2, 3, 100].map(count => retryDelay(count, 0.5))
  assert.deepEqual(delays, [2500, 5000, 10000, 10000, 10000])
})

test('재시도 간격은 기본 간격에서 최대 20%씩 달라진다', () => {
  assert.equal(retryDelay(0, 0), 2000)
  assert.equal(Math.round(retryDelay(3, 1)), 12000)
})

Object.defineProperty(globalThis, 'localStorage', {
  configurable: true, value: { getItem: () => 'id', setItem: () => {} },
})

function mountStream(t) {
  t.mock.timers.enable({ apis: ['setTimeout'] })
  const peers = []
  globalThis.MediaStream = class { addTrack() {} }
  globalThis.RTCPeerConnection = class {
    constructor() { peers.push(this) }
    addTransceiver() { return { receiver: {} } }
    createOffer() { return new Promise(() => {}) }
    close = t.mock.fn()
    disconnect() {
      this.connectionState = 'disconnected'
      this.onconnectionstatechange()
    }
  }
  const renderer = createRenderer({ createComment: () => ({}), insert() {}, remove() {} })
  const app = renderer.createApp({
    setup: () => useLiveStream('air', { value: null }, { isPreview: true }),
    render: () => null,
  })
  const stream = app.mount({})
  t.after(() => app.unmount())
  return { stream, peers }
}

test('종료 알림 뒤 연결이 끊겨도 1초 동안 마지막 장면을 유지하고 종료한다', (t) => {
  const { stream, peers } = mountStream(t)
  stream.handlePlaying()
  assert.equal(stream.viewer.isEnded, false)
  stream.end()
  assert.equal(stream.viewer.isEnded, true)
  peers[0].disconnect()
  t.mock.timers.tick(999)
  assert.equal(stream.viewer.status, 'LIVE')
  assert.equal(peers[0].close.mock.callCount(), 0)
  t.mock.timers.tick(1)
  assert.equal(peers[0].close.mock.callCount(), 1)
  stream.handlePlaying()
  stream.handleWaiting()
  assert.equal(stream.viewer.status, '방송 종료')
  assert.equal(stream.viewer.isLive, false)
  assert.equal(stream.viewer.isBuffering, false)
})

test('재연결 확인 중 종료 알림을 받으면 늦은 응답으로 다시 연결하지 않는다', async (t) => {
  const { stream, peers } = mountStream(t)
  const response = Promise.withResolvers()
  const fetch = t.mock.method(globalThis, 'fetch', () => response.promise)
  peers[0].disconnect()
  t.mock.timers.tick(3000)
  assert.equal(fetch.mock.callCount(), 1)
  stream.end()
  response.resolve(Response.json({ ended_at: null }))
  await setImmediate()
  t.mock.timers.tick(1000)
  assert.equal(peers.length, 1)
  assert.equal(stream.viewer.status, '방송 종료')
})

for (const [name, isPreview, expected] of [
  ['다시 연결되어 재생해도 시청 기록은 한 번만 보낸다', false, 1],
  ['미리보기는 시청 기록을 보내지 않는다', true, 0],
]) {
  test(name, (t) => {
    // 컴포넌트 밖에서 부르면 Vue가 남기는 생명주기 경고를 숨긴다.
    t.mock.method(console, 'warn', () => {})
    const fetch = t.mock.method(globalThis, 'fetch', async () => new Response(null, { status: 204 }))
    const { handlePlaying } = useLiveStream('air', { value: null }, { isPreview })
    for (let i = 0; i < 3; i += 1) handlePlaying()
    assert.equal(fetch.mock.callCount(), expected)
  })
}
