import assert from 'node:assert/strict'
import { test } from 'node:test'
import { fetchTempShorts } from './tempShorts.js'

test('임시 쇼츠 API에 신호를 전달하고 루트 상대 경로만 사용한다', async (t) => {
  const short = { video_url: '/1.mp4', thumbnail_url: '/1.jpg' }
  const unsafe = ['', '//other.com', 'https://other.com', 'data:x', 'x.mp4', '/\\other.com', 1]
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json([
    short, null, ...unsafe.map((video_url) => ({ video_url })),
    { video_url: '/2.mp4', thumbnail_url: '//other.com' },
    { video_url: '/3.mp4' },
  ]))
  const { signal } = new AbortController()
  assert.deepEqual(await fetchTempShorts(signal), [
    short,
    { video_url: '/2.mp4', thumbnail_url: null },
    { video_url: '/3.mp4', thumbnail_url: null },
  ])
  const [path, options] = fetch.mock.calls[0].arguments
  assert.equal(path, '/api/temp/shorts')
  assert.equal(options.signal, signal)
})

test('shuffle과 limit 옵션을 쿼리 파라미터로 전달한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json([]))
  await fetchTempShorts(undefined, { shuffle: true, limit: 12 })
  const [path] = fetch.mock.calls[0].arguments
  assert.equal(path, '/api/temp/shorts?shuffle=true&limit=12')
})

test('503, 잘못된 응답, 네트워크 오류에는 빈 배열을 반환한다', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => {
    throw new TypeError('offline')
  })
  const unavailable = Response.json([{ video_url: '/a' }], { status: 503 })
  fetch.mock.mockImplementationOnce(async () => unavailable)
  assert.deepEqual(await fetchTempShorts(), [])
  fetch.mock.mockImplementationOnce(async () => Response.json({}))
  assert.deepEqual(await fetchTempShorts(), [])
  assert.deepEqual(await fetchTempShorts(), [])
})
