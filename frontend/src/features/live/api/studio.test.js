import assert from 'node:assert/strict'
import test from 'node:test'
import { endSession, startSession } from './studio.js'

test('관리자 토큰으로 송출 세션을 시작하고 종료한다', async (t) => {
  const urls = []
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    urls.push(url)
    assert.equal(options.method, 'POST')
    assert.equal(options.headers.Authorization, 'Bearer test-admin')
    return Response.json({ id: 7 })
  })
  assert.equal((await startSession('live/1', 'test-admin')).id, 7)
  await endSession(7, 'test-admin')
  assert.deepEqual(urls, ['/api/live/studio/live%2F1/sessions/start', '/api/live/studio/sessions/7/end'])
})

test('종료된 방송, 만료된 로그인, 연결 실패를 구분한다', async (t) => {
  const replies = [
    [async () => Response.json({}, { status: 409 }), /종료된 방송/],
    [async () => Response.json({}, { status: 401 }), /다시 로그인/],
    [async () => { throw new TypeError('offline') }, /연결하지 못했습니다/],
  ]
  for (const [reply, message] of replies) {
    t.mock.method(globalThis, 'fetch', reply)
    await assert.rejects(startSession('1', 'test-admin'), message)
  }
})
