<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { fetchAllAnalyticsResults, fetchAllBroadcasts } from '../api/analytics.js'
import { dashboard, dailySales, previousPeriod } from '../data/analyticsMetrics.js'
import { formatKst } from '../data/pipelineOverview.js'
import AnalyticsKpiGrid from './AnalyticsKpiGrid.vue'
import AnalyticsDailyChart from './AnalyticsDailyChart.vue'
import AnalyticsBroadcastTable from './AnalyticsBroadcastTable.vue'
import AdminSavedItems from './AdminSavedItems.vue'

const day = 24 * 60 * 60 * 1000
const todayKst = Date.now() + (9 * day) / 24
const isoDay = (value) => new Date(value).toISOString().slice(0, 10)
const filters = ref({
  start_date: isoDay(todayKst - 6 * day),
  end_date: isoDay(todayKst),
  broadcast_key: '',
  metric: 'all',
})
const applied = ref({ ...filters.value })
const broadcasts = ref([])
const current = ref(null)
const previous = ref(null)
const failedShows = ref(false)
const error = ref('')
const isLoading = ref(false)
const resultHeading = ref(null)
let request

const missingKey = computed(() => filters.value.broadcast_key &&
  !broadcasts.value.some(show => show.route_key === filters.value.broadcast_key))
const days = computed(() => dailySales(current.value.rows, applied.value))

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
      error.value = err.message
      isLoading.value = false
      request.abort()
    }
  } finally {
    if (!signal.aborted) isLoading.value = false
  }
}

function openReport(report) {
  filters.value = {
    start_date: report.start_date, end_date: report.end_date,
    broadcast_key: report.broadcast_key || '',
    metric: report.metric === 'sentiment' ? 'all' : report.metric,
  }
  resultHeading.value?.focus()
  load()
}

onMounted(load)
onUnmounted(() => request?.abort())
</script>

<template>
  <section class="ops-panel analytics" aria-labelledby="analytics-heading">
    <div class="ops-panel-heading">
      <h2 id="analytics-heading" ref="resultHeading" tabindex="-1">통계 조회</h2>
    </div>
    <form class="ops-form" @submit.prevent="load()">
      <label>시작일 (KST) <input v-model="filters.start_date" type="date" required :max="filters.end_date"></label>
      <label>종료일 (KST) <input v-model="filters.end_date" type="date" required :min="filters.start_date"></label>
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
      <button class="ops-button ops-primary">조회</button>
    </form>
    <p v-if="isLoading" class="ops-muted" role="status">통계를 불러오는 중…</p>
    <div v-else-if="error" role="alert" class="ops-actions">
      <p class="ops-error">통계 조회 실패 · {{ error }}</p>
      <button class="ops-button" @click="load(applied)">다시 시도</button>
    </div>
    <template v-else-if="current">
      <p class="ops-muted">{{ applied.start_date }} ~ {{ applied.end_date }} (KST) · {{ broadcasts.find(b => b.route_key === applied.broadcast_key)?.title || applied.broadcast_key || '전체 방송' }}</p>
      <p class="ops-muted">마지막 집계 {{ current.updated == null ? '수집 전' : formatKst(new Date(current.updated)) }}</p>
      <p v-if="!previous" class="ops-error">직전 기간 조회에 실패해 증감을 표시할 수 없습니다.</p>
      <p v-if="failedShows" class="ops-error">방송 목록 조회 실패 · 방송 키로 표시하며 방송 건수와 진행 시간을 확인할 수 없습니다.</p>
      <p v-if="!current.rows.length" role="status">선택한 기간과 방송에 적재된 통계가 없습니다.</p>
      <AnalyticsKpiGrid :now="current" :before="previous" :metric="applied.metric" :failed-shows="failedShows" />
      <div v-if="applied.metric !== 'chat'" class="analytics-charts">
        <AnalyticsDailyChart :days="days" />
      </div>
      <AnalyticsBroadcastTable :rows="current.table" :metric="applied.metric" :failed-shows="failedShows" />
    </template>
  </section>
  <AdminSavedItems kind="reports" :defaults="filters" @open-report="openReport" />
</template>
