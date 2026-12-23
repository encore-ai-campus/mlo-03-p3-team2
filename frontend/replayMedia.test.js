import assert from 'node:assert/strict'
import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { after, before, test } from 'node:test'
import { createReplayHandler, LIVE_LOOP_PATH, parseRange } from './replayMedia.js'

let dir
let server
let base

before(async () => {
  dir = await mkdtemp(join(tmpdir(), 'replay-'))
  await writeFile(join(dir, 'show-1.mp4'), '0123456789')
  await writeFile(join(dir, 'show-1.jpg'), 'cover')
  await writeFile(join(dir, 'memo.txt'), 'private')
  const handler = createReplayHandler(dir)
  const loopHandler = createReplayHandler(dir, LIVE_LOOP_PATH)
  server = createServer((req, res) => (
    handler(req, res, () => loopHandler(req, res, () => res.writeHead(418).end()))
  ))
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve))
  base = `http://127.0.0.1:${server.address().port}`
})

after(async () => {
  server.closeAllConnections()
  await new Promise((resolve) => server.close(resolve))
  await rm(dir, { recursive: true })
})

test('Range 헤더를 시작·끝 위치로 해석한다', () => {
  assert.equal(parseRange(undefined, 10), null)
  assert.equal(parseRange('bytes=5-2', 10), null)
  assert.deepEqual(parseRange('bytes=0-', 10), { start: 0, end: 9 })
  assert.deepEqual(parseRange('bytes=2-99', 10), { start: 2, end: 9 })
  assert.deepEqual(parseRange('bytes=-3', 10), { start: 7, end: 9 })
  assert.equal(parseRange('bytes=10-', 10), false)
})

test('요청한 구간만 206으로 보낸다', async () => {
  const response = await fetch(`${base}/media/replays/show-1.mp4`, { headers: { Range: 'bytes=2-5' } })
  assert.equal(response.status, 206)
  assert.equal(response.headers.get('content-range'), 'bytes 2-5/10')
  assert.equal(response.headers.get('content-type'), 'video/mp4')
  assert.equal(await response.text(), '2345')
})

test('Range가 없으면 전체를, 범위를 벗어나면 416을 보낸다', async () => {
  const full = await fetch(`${base}/media/replays/show-1.mp4`)
  assert.equal(full.status, 200)
  assert.equal(await full.text(), '0123456789')
  const beyond = await fetch(`${base}/media/replays/show-1.mp4`, { headers: { Range: 'bytes=10-' } })
  assert.equal(beyond.status, 416)
})

test('상시 라이브 영상은 별도 경로로 보낸다', async () => {
  const response = await fetch(`${base}/media/live-loops/show-1.mp4`)
  assert.equal(response.status, 200)
  assert.equal(await response.text(), '0123456789')
})

test('표지 이미지를 image/jpeg로 보낸다', async () => {
  const response = await fetch(`${base}/media/replays/show-1.jpg`)
  assert.equal(response.headers.get('content-type'), 'image/jpeg')
  assert.equal(await response.text(), 'cover')
})

test('없는 영상, 영상·표지가 아닌 파일, 상위 경로는 404로 막고 다른 주소는 넘긴다', async () => {
  for (const name of ['none.mp4', 'memo.txt', '..%2Fsecret.mp4']) {
    assert.equal((await fetch(`${base}/media/replays/${name}`)).status, 404)
  }
  assert.equal((await fetch(`${base}/live/402`)).status, 418)
})
