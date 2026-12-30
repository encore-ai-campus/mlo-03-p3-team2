import assert from 'node:assert/strict'
import { test } from 'node:test'
import { fetchRecentChat, mergeMessages } from './recentChat.js'

const range = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => ({ id: from + i }))
const ids = (messages) => messages.map(({ id }) => id)

test('최근 채팅 10개만 가져오고 실패하면 빈 목록을 반환한다', async (t) => {
  const fetchMock = t.mock.method(globalThis, 'fetch', async () => Response.json(range(1, 60)))
  assert.deepEqual(await fetchRecentChat('a/1'), range(51, 60))
  assert.equal(fetchMock.mock.calls[0].arguments[0], '/api/live/broadcasts/a%2F1/chat')
  fetchMock.mock.mockImplementation(async () => Response.json({}, { status: 503 }))
  assert.deepEqual(await fetchRecentChat('1'), [])
})

test('앞선 채팅을 먼저 온 실시간 채팅과 중복 없이 순서대로 합친다', () => {
  assert.deepEqual(ids(mergeMessages(range(10, 11), range(1, 10))), ids(range(1, 11)))
  assert.deepEqual(ids(mergeMessages(range(1, 60), range(61, 61))), ids(range(2, 61)))
})
