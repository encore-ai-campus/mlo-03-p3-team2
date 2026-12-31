import { securityRule } from './securityRules.js'

const DAY = 86400000
const HOUR = 3600000
const serviceNames = {
  user: '이용자 API', admin: '관리자 API', video: '영상 API', live: '라이브 API',
  media: '영상 송출', frontend: '웹 화면', edge: '외부 진입점', other: '기타',
}
export const severityLabels = { danger: '높음', warning: '주의', info: '정보' }
export const statusLabels = { healthy: '정상', degraded: '확인 필요', unknown: '미확인' }
const severityOrder = ['danger', 'warning', 'info']

export const number = value => value?.toLocaleString('ko-KR') ?? '—'
export const serviceName = key => serviceNames[key] ?? key

export function formatBytes(bytes) {
  if (bytes == null) return '—'
  const units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB']
  let unit = 0
  while (bytes >= 1024 && unit < units.length - 1) {
    bytes /= 1024
    unit++
  }
  const digits = unit === 0 ? 0 : 1
  return bytes.toLocaleString('ko-KR', { minimumFractionDigits: digits, maximumFractionDigits: digits }) + ' ' + units[unit]
}

export function periodRange(days, now = Date.now()) {
  const kst = now + 9 * HOUR
  const date = offset => new Date(kst - offset * DAY).toISOString().slice(0, 10)
  return { startDate: date(days - 1), endDate: date(0), hour: new Date(kst).getUTCHours() }
}

export function trendBuckets(rows, days, range) {
  const totals = new Map()
  for (const row of rows) {
    const key = days === 1 ? row.hour_kst : row.event_date
    if (days === 1 && row.event_date !== range.endDate) continue
    const bucket = totals.get(key) ?? { alerts: 0, bytes: 0 }
    bucket.alerts += row.alert_count
    bucket.bytes += row.total_bytes
    totals.set(key, bucket)
  }
  const length = days === 1 ? range.hour + 1 : days
  return Array.from({ length }, (_, index) => {
    const date = new Date(Date.parse(range.startDate) + index * DAY).toISOString().slice(0, 10)
    const key = days === 1 ? index : date
    const label = days === 1 ? `${index}시` : date.slice(5).replace('-', '/')
    return { key, label, value: totals.get(key) ?? null }
  })
}

export function severityCounts(rows) {
  const counts = { danger: 0, warning: 0, info: 0 }
  for (const row of rows) counts[securityRule(row).severity] += row.alert_count
  return counts
}

export function posture(data, counts) {
  if (!data.gold_updated_at) return ['neutral', '미수집', '아직 수집된 보안 집계가 없습니다.']
  if (counts.danger) return ['danger', '높음', `심각도 높은 경보가 ${number(counts.danger)}건 있습니다. 탐지 규칙을 확인해 주세요.`]
  if (counts.warning) return ['warning', '주의', `확인이 필요한 경보가 ${number(counts.warning)}건 있습니다.`]
  if (data.is_stale) return ['warning', '주의', staleMessage]
  if (!data.has_data) return ['neutral', '미수집', '선택한 기간에 보안 집계가 없습니다.']
  if (counts.info) return ['info', '정보', `점검용 경보만 ${number(counts.info)}건 있습니다.`]
  if (data.pipeline_status.overall === 'degraded') {
    return ['warning', '주의', '탐지된 경보는 없지만 수집 단계 일부를 확인해야 합니다.']
  }
  if (data.pipeline_status.overall === 'unknown') {
    return ['neutral', '미확인', '탐지된 경보는 없지만 수집 상태를 확인할 수 없습니다.']
  }
  return ['success', '정상', '선택한 기간에 탐지된 경보가 없습니다.']
}

export const staleMessage = '보안 집계가 1시간 넘게 갱신되지 않았습니다.'

export function filterRules(rows, { service, severity, search, sort }) {
  const query = search.trim().toLowerCase()
  const byCount = (a, b) => b.alert_count - a.alert_count
  const byRecent = (a, b) => Date.parse(b.last_seen_at) - Date.parse(a.last_seen_at)
  const bySeverity = (a, b) => severityOrder.indexOf(a.severity) - severityOrder.indexOf(b.severity)
  const compare = { count: byCount, recent: byRecent, severity: bySeverity }[sort]
  return rows.map(row => ({ ...row, ...securityRule(row) }))
    .filter(row => (!service || row.target_service === service) &&
      (!severity || row.severity === severity) &&
      (!query || String(row.sid).includes(query) || row.name.toLowerCase().includes(query) ||
        row.msg?.toLowerCase().includes(query)))
    .sort((a, b) => compare(a, b) || byCount(a, b) || byRecent(a, b) || a.sid - b.sid)
}

export function pipelineSteps(stages) {
  return stages.map(stage => ({ ...stage, statusLabel: statusLabels[stage.status] }))
}
