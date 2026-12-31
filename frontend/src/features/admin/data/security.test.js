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
    { event_date: '2026-02-01', hour_kst: 0, target_service: 'user', alert_count: 0, total_bytes: 4 },
    { event_date: '2026-02-01', hour_kst: 0, target_service: 'admin', alert_count: 0, total_bytes: 3 },
    { event_date: '2026-02-01', hour_kst: 3, alert_count: 2, total_bytes: 5 },
  ]
  assert.deepEqual(trendBuckets(rows, 1, range).map(row => row.value), [{ alerts: 0, bytes: 7 }, null])
  const daily = trendBuckets(rows, 7, periodRange(7, now))
  assert.equal(daily[0].key, '2026-01-26')
  assert.equal(daily[0].value, null)
  assert.deepEqual(daily.at(-1).value, { alerts: 2, bytes: 12 })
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

test('첫 수집·심각도·지연·빈 기간·정보·수집 상태·정상 순서로 상태를 표시한다', () => {
  const data = { gold_updated_at: '2026-01-01T00:00:00Z', is_stale: true, has_data: true, pipeline_status: { overall: 'healthy' } }
  assert.equal(posture({ ...data, gold_updated_at: null }, { danger: 3 })[1], '미수집')
  assert.equal(posture(data, { danger: 2, warning: 4 })[1], '높음')
  assert.match(posture(data, { warning: 4 })[2], /4건/)
  assert.match(posture(data, { info: 3 })[2], /1시간/)
  assert.match(posture({ ...data, is_stale: false, has_data: false }, { info: 3 })[2], /선택한 기간/)
  assert.equal(posture({ ...data, is_stale: false }, { info: 3 })[1], '정보')
  const withPipeline = overall => ({ ...data, is_stale: false, pipeline_status: { overall } })
  assert.equal(posture(withPipeline('healthy'), {})[1], '정상')
  assert.equal(posture(withPipeline('degraded'), { info: 3 })[1], '정보')
  assert.deepEqual(posture(withPipeline('degraded'), {}), [
    'warning', '주의', '탐지된 경보는 없지만 수집 단계 일부를 확인해야 합니다.',
  ])
  assert.deepEqual(posture(withPipeline('unknown'), {}), [
    'neutral', '미확인', '탐지된 경보는 없지만 수집 상태를 확인할 수 없습니다.',
  ])
})

test('API 수집 단계의 순서와 세부 내용, 상태명을 유지하고 바이트 누락을 표시한다', () => {
  const steps = [
    { key: 'snort', label: 'haproxy-01 Snort 3', status: 'degraded', detail: '최근 10분 연결 기록 없음' },
    { key: 'fluent_bit', label: 'Fluent Bit', status: 'healthy', detail: '응답 정상' },
    { key: 'kafka', label: 'Kafka', status: 'unknown', detail: '상태를 조회할 수 없음' },
    { key: 'spark_gold', label: 'Spark Gold', status: 'healthy', detail: '12분 전 실행' },
  ]
  const statusLabels = ['확인 필요', '정상', '미확인', '정상']
  assert.deepEqual(pipelineSteps(steps), steps.map((step, i) => ({ ...step, statusLabel: statusLabels[i] })))
  assert.deepEqual([0, null, 1024, 1024 ** 2, 1024 ** 3].map(formatBytes), ['0 B', '—', '1.0 KB', '1.0 MB', '1.0 GB'])
})
