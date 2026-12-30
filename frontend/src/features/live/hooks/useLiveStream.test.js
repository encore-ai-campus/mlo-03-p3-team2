import assert from 'node:assert/strict'
import { test } from 'node:test'
import { useLiveStream } from './useLiveStream.js'

Object.defineProperty(globalThis, 'localStorage', {
  configurable: true, value: { getItem: () => 'id', setItem: () => {} },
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
