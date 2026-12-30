import test from 'node:test'
import assert from 'node:assert/strict'
import { dangerMessage, formatKst, labels, oldestFirst, percent } from './pipelineOverview.js'

test('UTC와 오프셋 시각을 한국 날짜로 표시하고 누락된 시각은 비운다', () => {
  assert.equal(formatKst('2026-12-30T15:01:02Z'), '2026-12-31 00:01:02 KST')
  assert.equal(formatKst('2026-12-30T16:01:02+01:00'), '2026-12-31 00:01:02 KST')
  assert.equal(formatKst(null), '—')
})

test('원본 최신순을 유지하고 표는 오래된 순으로 미실행과 실패를 구분한다', () => {
  const runs = [{ gold: 'failed' }, { gold: 'not_run' }]
  assert.deepEqual(oldestFirst(runs).map(run => labels[run.gold]), ['미실행', '실패'])
  assert.equal(runs[0].gold, 'failed')
  assert.equal(labels.warning, '확인 필요')
})

test('사용률은 소수 첫째 자리까지 내려 상태 기준을 넘지 않게 표시한다', () => {
  assert.equal(percent(69.96), '69.9%')
  assert.equal(percent(79.96), '79.9%')
  assert.equal(percent(80), '80.0%')
  assert.equal(percent(86.2), '86.2%')
})

test('서버 판정을 따르고 조회 실패한 노드는 경고에서 제외한다', () => {
  const items = [
    { status: 'ok', used_percent: 69.9 },
    { status: 'warning', used_percent: 70 },
    { status: 'warning', used_percent: 79.99 },
    { status: 'unavailable', used_percent: null },
  ]
  assert.equal(percent(79.99), '79.9%')
  assert.equal(dangerMessage(items), '')
  items.push({ label: 'MinIO 노트북 .161', status: 'danger', used_percent: 86.2 },
    { label: 'MinIO 노트북 .162', status: 'danger', used_percent: 80 })
  assert.equal(dangerMessage(items), '저장 공간 위험: MinIO 노트북 .161 86.2%, MinIO 노트북 .162 80.0%')
})
