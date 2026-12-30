import assert from 'node:assert/strict'
import { test } from 'node:test'
import { fetchReplayChat, messagesAt } from './replayChat.js'

const messages = Array.from({ length: 100 }, (_, id) => ({ id, offset_sec: id }))
const ids = (position) => messagesAt(messages, position).map(({ id }) => id)

test('재생 위치까지의 최근 채팅 60개를 보여주고 앞으로 돌아가면 되돌린다', () => {
  assert.deepEqual(ids(2.5), [0, 1, 2])
  assert.deepEqual([ids(99)[0], ids(99).length], [40, 60])
  assert.deepEqual(ids(0), [0])
})

test('채팅 파일이 없으면 빈 목록을 반환한다', async (t) => {
  const fetchMock = t.mock.method(globalThis, 'fetch', async () => Response.json(messages))
  assert.deepEqual(await fetchReplayChat('abc'), messages)
  assert.equal(fetchMock.mock.calls[0].arguments[0], '/media/replays/abc.json')
  fetchMock.mock.mockImplementation(async () => new Response('<Error/>', { status: 404 }))
  assert.deepEqual(await fetchReplayChat('abc'), [])
})
