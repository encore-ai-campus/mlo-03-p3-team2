<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchAllAnalyticsResults, fetchAllBroadcasts } from '../api/analytics.js'
import { dashboard, dailySales, previousPeriod } from '../data/analyticsMetrics.js'
import { formatDate, formatDateTime } from '../data/adminTime.js'
import AnalyticsKpiGrid from './AnalyticsKpiGrid.vue'
import AnalyticsDailyChart from './AnalyticsDailyChart.vue'
import AnalyticsBroadcastTable from './AnalyticsBroadcastTable.vue'
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'
import InfoTooltip from '../../../shared/components/InfoTooltip.vue'
import { queryText } from '../../../shared/query'
import { changeQuery } from '../../../shared/routeState'

const route = useRoute()
const router = useRouter()
const pagePath = route.path
const day = 24 * 60 * 60 * 1000
const todayKst = Date.now() + (9 * day) / 24
const isoDay = (value) => new Date(value).toISOString().slice(0, 10)
const defaults = {
  start_date: isoDay(todayKst - 6 * day),
  end_date: isoDay(todayKst),
  broadcast_key: '',
  metric: 'all',
}
const filters = ref({ ...defaults })
const applied = ref({ ...filters.value })
const queryHelp = computed(() => {
  const { start_date, end_date } = applied.value
  const appliedDays = (Date.parse(end_date) - Date.parse(start_date)) / day + 1
  return [
    '• 기본 조회: 오늘 포함 최근 7일(KST) 기준',
    `• 직전 기간 비교: 조회 일수(${appliedDays}일)와 동일한 직전 기간 대비 증감률`,
    '• 증감률 산식: (이번 기간 − 직전 기간) ÷ 직전 기간 × 100',
    '• 판매 및 채팅 수치는 종료된 방송만 집계 (당일 비교 시 종료일을 어제로 설정 권장)',
  ]
})
const broadcasts = ref([])
// 첫 응답 전에는 빈 값으로 실제 화면과 같은 자리를 만든다.
const current = ref(dashboard([], [], applied.value))
const previous = ref(null)
const failedShows = ref(false)
const error = ref('')
const isLoading = ref(true)
let request

const missingKey = computed(() => filters.value.broadcast_key &&
  !broadcasts.value.some(show => show.route_key === filters.value.broadcast_key))
const days = computed(() => dailySales(current.value.rows, applied.value))
const broadcastName = computed(() => {
  const key = applied.value.broadcast_key
  return broadcasts.value.find(show => show.route_key === key)?.title || key || '전체 방송'
})
const periodLabel = computed(() => `${formatDate(applied.value.start_date)} ~ ${formatDate(applied.value.end_date)}`)

async function load(query = filters.value) {
  request?.abort()
  request = new AbortController()
  const { signal } = request
  const period = { ...query }
  applied.value = period
  isLoading.value = true
  error.value = ''
  try {
    const prior = previousPeriod(period)
    const [rows, oldRows, shows] = await Promise.all([
      fetchAllAnalyticsResults(period, signal),
      fetchAllAnalyticsResults(prior, signal).catch(() => null),
      fetchAllBroadcasts(signal).catch(() => null),
    ])
    if (signal.aborted) return
    failedShows.value = shows === null
    broadcasts.value = shows ?? []
    current.value = dashboard(rows, broadcasts.value, period)
    previous.value = oldRows && dashboard(oldRows, broadcasts.value, prior)
  } catch (err) {
    if (!signal.aborted) {
      error.value = err.message || '통계를 불러오지 못했습니다.'
      isLoading.value = false
      request.abort()
    }
  } finally {
    if (!signal.aborted) isLoading.value = false
  }
}

function isDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const time = Date.parse(value)
  return Number.isFinite(time) && isoDay(time) === value
}

function validFilters(start, end, broadcastKey, metric) {
  if (!isDate(start) || !isDate(end) || start > end || !['all', 'sales', 'chat'].includes(metric)) {
    return { ...defaults }
  }
  return { start_date: start, end_date: end, broadcast_key: broadcastKey, metric }
}

watch([
  () => queryText(route.query.start_date),
  () => queryText(route.query.end_date),
  () => queryText(route.query.broadcast),
  () => queryText(route.query.metric),
], ([start, end, key, metric]) => {
  if (route.path !== pagePath) return
  const [startDate, endDate] = start || end ? [start, end] : [defaults.start_date, defaults.end_date]
  filters.value = validFilters(startDate, endDate, key, metric || 'all')
  load()
}, { immediate: true })

function submit() {
  const { start_date, end_date, broadcast_key, metric } = filters.value
  const next = validFilters(start_date, end_date, broadcast_key, metric)
  filters.value = next
  if (Object.keys(next).every(key => next[key] === applied.value[key])) return load(next)
  changeQuery(router, {
    start_date: next.start_date,
    end_date: next.end_date,
    broadcast: next.broadcast_key,
    metric: next.metric,
  })
}
onUnmounted(() => request?.abort())
</script>

<template>
  <section class="core-metrics" aria-label="핵심 지표">
    <p class="ops-muted">{{ periodLabel }} · {{ broadcastName }}</p>
    <AnalyticsKpiGrid core :now="current" :before="previous" :period="applied" :is-loading="isLoading"
                      :class="{ 'is-skeleton': isLoading }" :aria-hidden="isLoading" />
  </section>
  <section class="ops-panel analytics query-panel" aria-labelledby="analytics-heading">
    <div class="ops-panel-heading">
      <h2 id="analytics-heading">통계 조회</h2>
      <div v-if="!error" class="query-updated" :class="{ 'is-skeleton': isLoading }"
           :aria-hidden="isLoading" :inert="isLoading">
        <p class="ops-muted skeleton-text">마지막 집계 {{ current.updated == null ? '수집 전' : formatDateTime(current.updated) }}</p>
      </div>
    </div>
    <form class="ops-form" @submit.prevent="submit">
      <label>시작일 <input v-model="filters.start_date" type="date" required :max="filters.end_date"></label>
      <label>종료일 <input v-model="filters.end_date" type="date" required :min="filters.start_date"></label>
      <label class="analytics-select">방송
        <select v-model="filters.broadcast_key">
          <option value="">전체 방송</option>
          <option v-if="missingKey" :value="filters.broadcast_key">{{ filters.broadcast_key }}</option>
          <option v-for="show in broadcasts" :key="show.route_key" :value="show.route_key">
            {{ show.title || show.route_key }}
          </option>
        </select>
      </label>
      <label>지표
        <select v-model="filters.metric">
          <option value="all">전체 지표</option><option value="sales">판매</option>
          <option value="chat">채팅</option>
        </select>
      </label>
      <div class="query-actions">
        <button class="ops-button ops-primary">조회</button>
        <InfoTooltip label="조회 기준 안내" text="조회 기준 안내" :lines="queryHelp" />
      </div>
    </form>
    <span v-if="isLoading" class="loading-status" role="status">통계를 불러오는 중</span>
    <div v-if="error" role="alert" class="ops-actions">
      <p class="ops-error">통계 조회 실패 · {{ error }}</p>
      <button class="ops-button" @click="load(applied)">다시 시도</button>
    </div>
    <div v-else-if="!isLoading && (!previous || failedShows || !current.rows.length)">
      <p v-if="!previous" class="ops-error">직전 기간 조회에 실패해 증감을 표시할 수 없습니다.</p>
      <p v-if="failedShows" class="ops-error">방송 목록 조회 실패 · 방송 키로 표시하며 방송 건수와 진행 시간을 확인할 수 없습니다.</p>
      <p v-if="!current.rows.length" role="status">선택한 기간과 방송에 적재된 통계가 없습니다.</p>
    </div>
  </section>
  <section v-if="!error" class="ops-panel analytics" aria-label="상세 통계"
           :class="{ 'is-skeleton': isLoading }" :aria-hidden="isLoading" :inert="isLoading">
    <AnalyticsKpiGrid :now="current" :before="previous" :period="applied" :metric="applied.metric" :failed-shows="failedShows" :is-loading="isLoading" />
    <div v-if="applied.metric !== 'chat'" class="analytics-charts">
      <AnalyticsDailyChart :days="days" />
      <LoadingSpinner v-if="isLoading" />
    </div>
    <AnalyticsBroadcastTable :period="applied" :rows="current.table" :metric="applied.metric" :failed-shows="failedShows" :is-loading="isLoading" />
  </section>
</template>

<style scoped>
.query-panel { padding-block: 16px; }
.query-panel .ops-panel-heading { flex-wrap: nowrap; margin-bottom: 10px; }
.query-updated { text-align: right; }
.query-updated .ops-muted { margin-block: 0; }
.query-panel .ops-form { padding-block: 12px; margin-bottom: 0; }
.core-metrics { overflow-wrap: anywhere; }
.query-actions { display: flex; align-items: center; gap: 12px; }
@media (min-width: 768px) {
  .core-metrics :deep(.analytics-grid) { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
</style>
