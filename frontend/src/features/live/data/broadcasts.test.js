import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { runInNewContext } from 'node:vm'
import { broadcasts } from './broadcasts.js'

const window = {}
const demoData = new URL('../../../../public/liveon/js/data.js', import.meta.url)
runInNewContext(readFileSync(demoData, 'utf8'), { window })
const { LIVES, SCHEDULE, CLIPS, REPLAYS, BROADCASTS } = window.LO_DATA

test('감귤 방송 상세 주소는 홈의 감귤 상품 데이터를 가리킨다', () => {
  const broadcast = BROADCASTS.get('102')
  assert.equal(broadcast.id, 'l2')
  assert.match(broadcast.products[0].name, /감귤/)
})

test('모든 방송이 중복 없는 숫자 상세 주소를 사용한다', () => {
  const demoBroadcasts = [...LIVES, ...SCHEDULE, ...CLIPS, ...REPLAYS]
  const ids = [...broadcasts, ...demoBroadcasts].map(({ routeId }) => String(routeId))
  assert.equal(new Set(ids).size, ids.length)
  for (const id of ids) assert.match(id, /^[1-9]\d*$/)
  for (const item of demoBroadcasts) assert.equal(BROADCASTS.get(String(item.routeId)), item)
})
