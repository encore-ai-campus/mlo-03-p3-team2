import assert from 'node:assert/strict'
import { afterEach, beforeEach, mock, test } from 'node:test'
import { publishStream } from './whipPublisher.js'

const stream = { getTracks: () => [{ kind: 'video' }, { kind: 'audio' }] }
let peers
let requests
let reply
let states
let publisher

class FakePeer {
  iceGatheringState = 'complete'
  isClosed = false
  tracks = []

  constructor() { peers.push(this) }
  addTransceiver(track, options) {
    this.tracks.push([track.kind, options.direction])
    return {
      setCodecPreferences: (codecs) => { this.codecs = codecs },
      sender: {
        getParameters: () => ({}),
        setParameters: async (params) => { this.params = params },
      },
    }
  }
  async createOffer() { return { type: 'offer', sdp: 'offer' } }
  async setLocalDescription(description) { this.localDescription = description }
  async setRemoteDescription(description) { this.remoteDescription = description }
  close() { this.isClosed = true }
  change(state) {
    this.connectionState = state
    this.onconnectionstatechange()
  }
}

const flush = () => new Promise((resolve) => { setImmediate(resolve) })
async function tick(ms) {
  mock.timers.tick(ms)
  await flush()
}
async function connected() {
  await flush()
  peers.at(-1).change('connected')
  await tick(1500)
}
const count = (method) => requests.filter(([name]) => name === method).length

beforeEach(async () => {
  mock.timers.enable({ apis: ['setTimeout', 'Date'] })
  peers = []
  requests = []
  states = []
  reply = { POST: 201, PATCH: 204, DELETE: 200 }
  globalThis.RTCPeerConnection = FakePeer
  globalThis.RTCRtpSender = {
    getCapabilities: () => ({ codecs: [{ mimeType: 'video/VP8' }, { mimeType: 'video/H264' }] }),
  }
  mock.method(globalThis, 'fetch', async (url, { method }) => {
    requests.push([method, url])
    if (reply[method] === 'offline') throw new TypeError('offline')
    const body = method === 'POST' ? 'answer' : null
    const headers = method === 'POST' ? { Location: `${url}/${count('POST')}` } : {}
    return new Response(body, { status: reply[method], headers })
  })
  publisher = publishStream('live-1', stream, (state) => states.push(state))
  await flush()
})
afterEach(async () => {
  await publisher.stop()
  mock.timers.reset()
  mock.restoreAll()
})

test('세션이 남아 있는 것을 확인한 뒤에만 송출 중으로 바꾼다', async () => {
  assert.deepEqual(requests, [['POST', '/media/live-1/whip']])
  assert.deepEqual(peers[0].tracks, [['video', 'sendonly'], ['audio', 'sendonly']])
  assert.equal(peers[0].remoteDescription.sdp, 'answer')
  peers[0].change('connected')
  await tick(1499)
  assert.deepEqual(states, ['connecting'])
  await tick(1)
  assert.deepEqual(states, ['connecting', 'live'])
})

test('영상은 H.264로 보내고 해상도를 유지한다', () => {
  assert.deepEqual(peers[0].codecs, [{ mimeType: 'video/H264' }])
  assert.equal(peers[0].params.degradationPreference, 'maintain-resolution')
})

test('끊기면 이전 세션을 지우고 다시 송출한다', async () => {
  await connected()
  peers[0].change('disconnected')
  assert.equal(states.at(-1), 'reconnecting')
  assert.equal(peers[0].isClosed, true)
  await tick(2500)
  assert.deepEqual(requests.slice(-2), [
    ['DELETE', '/media/live-1/whip/1'],
    ['POST', '/media/live-1/whip'],
  ])
  await connected()
  assert.equal(states.at(-1), 'live')
})

test('네트워크가 돌아올 때까지 재시도하고 이전 세션도 다시 지운다', async () => {
  await connected()
  reply = { POST: 'offline', PATCH: 'offline', DELETE: 'offline' }
  peers[0].change('failed')
  for (let i = 0; i < 40; i += 1) await tick(2500)
  assert.equal(states.at(-1), 'reconnecting')
  reply = { POST: 201, PATCH: 204, DELETE: 200 }
  await tick(2500)
  assert.deepEqual(requests.at(-2), ['DELETE', '/media/live-1/whip/1'])
  await connected()
  assert.equal(states.at(-1), 'live')
})

test('이미 송출 중이면 기다렸다가 45초가 지나면 멈춘다', async () => {
  reply.PATCH = 404
  await connected()
  assert.equal(states.at(-1), 'waiting')
  for (let i = 0; i < 20 && states.at(-1) !== 'occupied'; i += 1) {
    await tick(2500)
    await connected()
  }
  assert.equal(states.at(-1), 'occupied')
  const sent = count('POST')
  await tick(60_000)
  assert.equal(count('POST'), sent)
})

test('이전 송출이 정리되면 이어서 송출한다', async () => {
  reply.PATCH = 404
  await connected()
  reply.PATCH = 204
  await tick(2500)
  await connected()
  assert.deepEqual(states, ['connecting', 'waiting', 'live'])
})

test('멈추면 세션을 지우고 다시 연결하지 않는다', async () => {
  await connected()
  await publisher.stop()
  assert.deepEqual(requests.at(-1), ['DELETE', '/media/live-1/whip/1'])
  await tick(60_000)
  assert.equal(count('POST'), 1)
  assert.equal(peers[0].isClosed, true)
})
