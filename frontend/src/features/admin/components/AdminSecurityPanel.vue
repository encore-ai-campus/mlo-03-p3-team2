<script setup>
import { computed, onMounted, ref } from 'vue'
import { fetchAdminSecurityOverview } from '../api/security.js'
import { formatDateTime } from '../data/adminTime.js'
import SecurityHourlyChart from './SecurityHourlyChart.vue'

const periods = [[1, '24시간'], [7, '7일'], [30, '30일']]
const stages = [
  ['snort', 'haproxy-01 Snort 3'], ['fluent_bit', 'Fluent Bit'],
  ['kafka', 'Kafka'], ['spark_gold', 'Spark Gold'],
]
const labels = { healthy: '정상', degraded: '주의', alert: '경보', unknown: '미확인', offline: '미연동' }
const errorHeading = '보안 관제 API에 연결할 수 없습니다.'
const localRules = {
  1000001: { buffer: 'http_raw_uri', description: '테스트 프로브 (/snort-test)' },
  1000002: { buffer: 'http_raw_uri', description: '경로 탐색 시도 (../)' },
  1000003: { buffer: 'http_uri', description: 'SQL Injection URI (UNION SELECT)' },
  1000004: { buffer: 'http_client_body', description: 'SQL Injection 본문 (UNION SELECT)' },
}
const days = ref(1)
const overview = ref(null)
const loading = ref(true)
const error = ref(null)
const summary = computed(() => overview.value?.summary ?? {})
const pipeline = computed(() => overview.value?.pipeline_status ?? {})
const overall = computed(() => pipeline.value.overall || 'unknown')
const steps = computed(() => stages.map(([key, label]) => {
  const stage = pipeline.value.stages?.find(item => item.key === key)
  return { key, label, status: stage?.status || 'unknown', detail: stage?.detail }
}))
const services = computed(() => ['user', 'admin', 'video', 'live'].map(name => ({
  name, count: overview.value?.services?.find(row => row.target_service === name)?.alert_count ?? 0,
})))
const format = value => value?.toLocaleString('ko-KR') ?? '—'

function formatBytes(bytes) {
  if (bytes == null) return '—'
  const units = ['B', 'KB', 'MB', 'GB']
  let unit = 0
  while (bytes >= 1024 && unit < units.length - 1) {
    bytes /= 1024
    unit++
  }
  const digits = unit === 0 ? 0 : 1
  return bytes.toLocaleString('ko-KR', { minimumFractionDigits: digits, maximumFractionDigits: digits }) + ' ' + units[unit]
}

const posture = computed(() => {
  const { total_alerts: count, posture } = summary.value
  if (overall.value === 'degraded' || steps.value.some(step => step.status === 'degraded')) {
    return ['degraded', '수집 파이프라인 일부 구간에서 지연 또는 점검이 필요합니다.']
  }
  if (count > 0) return ['alert', `최근 선택 기간 동안 침입 탐지 경보 ${format(count)}건이 기록되었습니다. 아래 SID 룰과 유입 IP를 확인하세요.`]
  if (posture === 'warning') return ['degraded', '수집 파이프라인 일부 구간에서 지연 또는 점검이 필요합니다.']
  if (count === 0 && overall.value === 'healthy') {
    return ['healthy', '최근 선택 기간 동안 탐지된 침입 경보가 없으며 패시브 IDS 수집이 정상 동작 중입니다.']
  }
  return ['unknown', '수집 상태와 경보 집계를 아직 확인할 수 없습니다.']
})

async function load(period) {
  days.value = period
  loading.value = true
  error.value = null
  const today = Date.now() + 9 * 3600000
  const date = offset => new Date(today - offset * 86400000).toISOString().slice(0, 10)
  try {
    overview.value = await fetchAdminSecurityOverview({ startDate: date(period - 1), endDate: date(0) })
  } catch (cause) {
    overview.value = null
    error.value = cause
  } finally {
    loading.value = false
  }
}
onMounted(() => load(days.value))

const dialog = ref(null)
const selected = ref(null)
let startedOutside = false

function showDetail(row) {
  const rule = localRules[row.sid]
  selected.value = {
    ...row,
    buffer: row.buffer ?? row.inspection_buffer ?? rule?.buffer,
    description: row.description ?? rule?.description,
  }
  dialog.value.showModal()
}

function resetDetail() {
  dialog.value.returnValue = ''
  selected.value = null
}

function outside(event) {
  if ('closedBy' in HTMLDialogElement.prototype) return false
  const { left, right, top, bottom } = dialog.value.getBoundingClientRect()
  return event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom
}

function finishPointer(event) {
  if (startedOutside && outside(event)) dialog.value.close()
  startedOutside = false
}

const tables = [
  {
    key: 'sids', title: 'SID 경보 상세', empty: '표시할 SID 경보가 없습니다.',
    columns: [['sid', 'SID'], ['msg', '룰 이름'], ['target_service', '대상 서비스'],
      ['alert_count', '탐지 건수'], ['last_seen_at', '최근 탐지'], ['detail', '상세']],
  },
  {
    key: 'inbound_clients', title: '외부 유입 IP 감시', empty: '표시할 외부 유입 IP가 없습니다.',
    columns: [['orig_h', '클라이언트 IP'], ['conn_count', '연결 수'], ['bytes', '송신/수신 바이트'],
      ['alert_count', '경보 수'], ['last_seen_at', '최근 활동']],
  },
]
</script>

<template>
  <div class="security">
    <div class="security-tools">
      <div class="security-period" role="group" aria-label="조회 기간">
        <button v-for="[period, label] in periods" :key="period" :aria-pressed="days === period"
          :disabled="loading" @click="load(period)">{{ label }}</button>
      </div>
      <span v-if="overview && !loading" class="security-badge">최근 동기화 {{ formatDateTime(overview.gold_updated_at) }}</span>
      <button class="ops-button ops-primary" :disabled="loading" @click="load(days)">새로고침</button>
    </div>
    <p v-if="loading" role="status">보안 관제 데이터를 불러오는 중입니다...</p>
    <section v-else-if="error" class="security-card" role="alert">
      <span class="security-badge" data-status="offline">미연동</span> {{ errorHeading }}
      <p v-if="error.status === 404" class="ops-muted">어드민 백엔드 보안 API(/api/admin/security/overview) 배포 후 데이터가 표시됩니다.</p>
      <p v-else-if="error.message && error.message !== errorHeading" class="ops-muted">{{ error.message }}</p>
      <button class="ops-button ops-primary" @click="load(days)">다시 시도</button>
    </section>
    <template v-else-if="overview">
      <p role="status"><span class="security-badge" :data-status="posture[0]">{{ labels[posture[0]] }}</span> {{ posture[1] }}</p>
      <div class="analytics-grid core-metrics">
        <article class="ops-source"><h3>탐지 경보</h3><strong>{{ format(summary.total_alerts) }}</strong> 건</article>
        <article class="ops-source"><h3>활성 SID 룰</h3><strong>{{ format(summary.active_sids) }}</strong> <small>/ 4종</small></article>
        <article class="ops-source"><h3>외부 유입 IP</h3><strong>{{ format(summary.external_clients) }}</strong> 개</article>
        <article class="ops-source"><h3>수집 파이프라인</h3>
          <span class="security-badge" :data-status="overall">{{ labels[overall] ?? '미확인' }}</span>
        </article>
      </div>
      <div class="security-charts">
        <section class="security-card">
          <h2>시간대별 경보·연결 추이</h2>
          <SecurityHourlyChart :rows="overview.hourly ?? []" />
        </section>
        <section class="security-card">
          <h2>서비스별 탐지 분포</h2>
          <div v-for="service in services" :key="service.name" class="security-service">
            {{ service.name }}
            <progress :aria-label="service.name" :value="service.count" :max="summary.total_alerts || 1"></progress>
            {{ format(service.count) }}건
          </div>
        </section>
      </div>
      <section v-for="{ key, title, columns, empty } in tables" :key="key" class="security-card">
        <h2 :id="key">{{ title }}</h2>
        <div v-if="overview[key]?.length" tabindex="0" role="region" :aria-labelledby="key" class="security-table-wrap">
          <table class="ops-table">
            <thead><tr><th v-for="[field, label] in columns" :key="field" scope="col">{{ label }}</th></tr></thead>
            <tbody>
              <tr v-for="(row, index) in overview[key]" :key="index">
                <th scope="row" :style="{ '--label': JSON.stringify(columns[0][1]) }">{{ row[columns[0][0]] ?? '—' }}</th>
                <td v-for="[field, label] in columns.slice(1)" :key="field" :style="{ '--label': JSON.stringify(label) }">
                  <button v-if="field === 'detail'" class="ops-button" @click="showDetail(row)">상세 보기</button>
                  <template v-else-if="field === 'last_seen_at'">{{ formatDateTime(row[field]) }}</template>
                  <template v-else-if="field === 'bytes'">{{ formatBytes(row.orig_bytes) }} / {{ formatBytes(row.resp_bytes) }}</template>
                  <template v-else>{{ format(row[field]) }}</template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="ops-muted">{{ empty }}</p>
      </section>
      <section class="security-card">
        <h2>4단계 수집 파이프라인 상태</h2>
        <ol class="security-steps">
          <li v-for="step in steps" :key="step.key">
            <b>{{ step.label }}</b>
            <span class="security-badge" :data-status="step.status">{{ labels[step.status] ?? '미확인' }}</span>
            <p v-if="step.detail" class="ops-muted">{{ step.detail }}</p>
          </li>
        </ol>
      </section>
      <dialog ref="dialog" closedby="any" aria-labelledby="security-detail" @close="resetDetail"
        @pointerdown="startedOutside = outside($event)" @pointerup="finishPointer">
        <h1 id="security-detail">SID 경보 상세</h1>
        <dl v-if="selected">
          <dt>SID</dt><dd>{{ selected.sid }}</dd>
          <dt>룰 이름</dt><dd>{{ selected.msg ?? '—' }}</dd>
          <dt>대상 서비스</dt><dd>{{ selected.target_service ?? '—' }}</dd>
          <dt>검사 버퍼/설명</dt><dd>{{ selected.buffer ?? '—' }} / {{ selected.description ?? '—' }}</dd>
          <dt>탐지 건수</dt><dd>{{ format(selected.alert_count) }}</dd>
          <dt>최근 탐지 시각</dt><dd>{{ formatDateTime(selected.last_seen_at) }}</dd>
        </dl>
        <p class="ops-muted">패시브 IDS 모드(차단 없음)로 기록된 경보입니다.</p>
        <form method="dialog"><button class="ops-button ops-primary" autofocus>닫기</button></form>
      </dialog>
    </template>
  </div>
</template>
