import test from 'node:test'
import assert from 'node:assert/strict'
import { dangerMessage, labels, recentRunsOldestFirst, percent, storageDisplayNames } from './pipelineOverview.js'

test('최신 실행 12개까지 오래된 순으로 표시하고 서버 배열은 유지한다', () => {
  const runs = [{ gold: 'failed' }, { gold: 'not_run' }]
  assert.deepEqual(recentRunsOldestFirst(runs).map(run => labels[run.gold]), ['미실행', '실패'])
  assert.equal(runs[0].gold, 'failed')
  const latestFirst = Array.from({ length: 13 }, (_, index) => 13 - index)
  Object.freeze(latestFirst)
  assert.deepEqual(recentRunsOldestFirst(latestFirst), [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13])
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
    { key: 'recording', label: '녹화 서버 .173', status: 'ok' },
    { label: 'MinIO 노트북 .161', status: 'unavailable' },
    { label: 'MinIO 노트북 192.168.0.162', status: 'danger', used_percent: 80 },
  ]
  assert.deepEqual(storageDisplayNames(items).map(item => item.label), ['녹화 임시 저장', 'MinIO 노트북 1', 'MinIO 노트북 2'])
  assert.equal(dangerMessage(items), '저장 공간 위험: MinIO 노트북 2 80.0%')
  assert.equal(items[0].label, '녹화 서버 .173')
})
