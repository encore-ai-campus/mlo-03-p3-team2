import assert from 'node:assert/strict'
import { test } from 'node:test'
import demoData from './demoBroadcasts.js'
import { findStudioBroadcast } from './studioBroadcasts.js'

const { LIVES, SCHEDULE, CLIPS, REPLAYS } = demoData

test('모든 목업 LIVE 방송을 경로의 문자열 ID와 숫자 ID로 찾는다', () => {
  assert.equal(LIVES.length, 14)
  for (const broadcast of LIVES) {
    assert.equal(findStudioBroadcast(String(broadcast.routeId), LIVES), broadcast)
    assert.equal(findStudioBroadcast(broadcast.routeId, LIVES), broadcast)
  }
})

test('예고, 숏클립, 다시보기와 목록 밖 ID는 송출 및 실시간 시청 대상에서 제외한다', () => {
  for (const { routeId } of [...SCHEDULE, ...CLIPS, ...REPLAYS]) {
    assert.equal(findStudioBroadcast(routeId, LIVES), undefined)
  }
  for (const id of [undefined, '1', '0', '999', '0103', 'unknown']) {
    assert.equal(findStudioBroadcast(id, LIVES), undefined)
  }
})
