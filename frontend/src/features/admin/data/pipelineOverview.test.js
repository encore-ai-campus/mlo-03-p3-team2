import test from 'node:test'
import assert from 'node:assert/strict'
import { dangerMessage, labels, recentRuns, percent, storageDisplayNames } from './pipelineOverview.js'

test('서버 최신순을 유지하고 최근 집계 실행은 최대 12개를 표시한다', () => {
  const runs = [{ gold: 'failed' }, { gold: 'not_run' }]
  assert.deepEqual(recentRuns(runs).map(run => labels[run.gold]), ['실패', '미실행'])
  assert.equal(runs[0].gold, 'failed')
  const latestFirst = Array.from({ length: 13 }, (_, index) => 13 - index)
  assert.deepEqual(recentRuns(latestFirst), latestFirst.slice(0, 12))
  assert.equal(latestFirst.length, 13)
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
})

test('IP를 숨기고 위험 경고에도 전체 목록 기준 번호를 쓴다', () => {
  const items = [
    { label: 'MinIO 노트북 .161', status: 'unavailable' },
    { label: 'MinIO 노트북 192.168.0.162', status: 'danger', used_percent: 80 },
    { label: '녹화 서버 192.168.0.10', status: 'ok' },
  ]
  assert.deepEqual(storageDisplayNames(items).map(item => item.label), ['MinIO 노트북 1', 'MinIO 노트북 2', '녹화 서버'])
  assert.equal(dangerMessage(items), '저장 공간 위험: MinIO 노트북 2 80.0%')
  assert.equal(items[0].label, 'MinIO 노트북 .161')
})
