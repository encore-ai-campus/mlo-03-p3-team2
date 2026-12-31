import test from 'node:test'
import assert from 'node:assert/strict'
import {
  filterRules, formatBytes, periodRange, pipelineSteps, posture, severityCounts, trendBuckets,
} from './security.js'
import { securityRule } from './securityRules.js'

test('KST 자정에 기간을 바꾸고 집계 없는 칸과 실제 0을 구분한다', () => {
  const now = Date.parse('2026-01-31T16:00:00Z')
  const range = periodRange(1, now)
  assert.deepEqual(range, { startDate: '2026-02-01', endDate: '2026-02-01', hour: 1 })
  const rows = [
    { event_date: '2026-01-31', hour_kst: 23, alert_count: 1, total_bytes: 7 },
    { event_date: '2026-02-01', hour_kst: 0, alert_count: 0, total_bytes: 4 },
    { event_date: '2026-02-01', hour_kst: 3, alert_count: 2, total_bytes: 5 },
  ]
  assert.deepEqual(trendBuckets(rows, 1, range).map(row => row.value), [{ alerts: 0, bytes: 4 }, null])
  const daily = trendBuckets(rows, 7, periodRange(7, now))
  assert.equal(daily[0].key, '2026-01-26')
  assert.equal(daily[0].value, null)
  assert.deepEqual(daily.at(-1).value, { alerts: 2, bytes: 9 })
})

const rules = [
  { sid: 1000001, msg: 'CHECK', target_service: 'user', alert_count: 8, last_seen_at: '2026-01-01T00:00:00Z' },
  { sid: 1000003, msg: 'API MSG', target_service: 'admin', alert_count: 2, last_seen_at: '2026-01-02T00:00:00Z' },
  { sid: 42, msg: '서버 규칙', target_service: 'user', alert_count: 1, last_seen_at: '2026-01-03T00:00:00Z' },
]
test('정의된 규칙과 미등록 규칙에 맞춰 합산·검색·필터·정렬한다', () => {
  assert.deepEqual(severityCounts(rules), { danger: 2, warning: 1, info: 8 })
  assert.equal(securityRule(rules[1]).number, '1:1000003:1')
  assert.deepEqual(securityRule(rules[2]), {
    severity: 'warning', name: '서버 규칙', number: 'SID 42', ports: '—',
    description: '등록되지 않은 규칙입니다. 센서의 규칙 파일에서 내용을 확인해 주세요.',
  })
  const keys = options => filterRules(rules, { search: '', sort: 'count', ...options }).map(row => row.sid)
  assert.deepEqual(keys({}), [1000001, 1000003, 42])
  assert.deepEqual(keys({ sort: 'recent' }), [42, 1000003, 1000001])
  assert.deepEqual(keys({ sort: 'severity' }), [1000003, 42, 1000001])
  assert.deepEqual(keys({ severity: 'warning', service: 'user', search: '서버' }), [42])
  assert.deepEqual(keys({ search: ' 000003 ' }), [1000003])
  assert.deepEqual(keys({ search: 'api msg', service: 'user' }), [])
})

test('첫 수집·심각도·지연·빈 기간·정보·정상 순서로 상태를 표시한다', () => {
  const data = { gold_updated_at: '2026-01-01T00:00:00Z', is_stale: true, has_data: true }
  assert.equal(posture({ ...data, gold_updated_at: null }, { danger: 3 })[1], '미수집')
  assert.equal(posture(data, { danger: 2, warning: 4 })[1], '높음')
  assert.match(posture(data, { warning: 4 })[2], /4건/)
  assert.match(posture(data, { info: 3 })[2], /1시간/)
  assert.match(posture({ ...data, is_stale: false, has_data: false }, { info: 3 })[2], /선택한 기간/)
  assert.equal(posture({ ...data, is_stale: false }, { info: 3 })[1], '정보')
  assert.equal(posture({ ...data, is_stale: false }, {})[1], '정상')
})

test('원본·정리 중 더 나쁜 상태와 바이트 누락을 표시한다', () => {
  assert.equal(pipelineSteps([{ key: 'bronze', status: 'running' }, { key: 'silver', status: 'failed' }])[2].status, 'failed')
  assert.deepEqual([0, null, 1024, 1024 ** 2, 1024 ** 3].map(formatBytes), ['0 B', '—', '1.0 KB', '1.0 MB', '1.0 GB'])
})
