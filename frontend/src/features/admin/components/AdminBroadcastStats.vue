<script setup>
import { computed, onMounted, onScopeDispose, ref, watch } from 'vue'
import { fetchAllAnalyticsResults } from '../api/analytics.js'
import { broadcastStatsCards, broadcastStatsState, dashboard, dailySales, kstDate, timestamp } from '../data/analyticsMetrics.js'
import { formatDate } from '../data/adminTime.js'
import AdminLiveStats from './AdminLiveStats.vue'
import AnalyticsDailyChart from './AnalyticsDailyChart.vue'

const props = defineProps({
  detail: { type: Object, required: true },
  startDate: String,
  endDate: String,
})
const emit = defineEmits(['ended'])

const observedEnd = ref(null)
const endedAt = computed(() => props.detail.ended_at || (
  observedEnd.value?.key === props.detail.route_key && observedEnd.value.start === props.detail.started_at
    ? observedEnd.value.time : null
))
const period = computed(() => {
  const start = timestamp(props.detail.started_at)
  if (start === null) return null
  return {
    broadcast_key: props.detail.route_key,
    start_date: props.startDate || kstDate(start),
    end_date: props.endDate || kstDate(Math.max(Date.now(), timestamp(endedAt.value) ?? 0)),
  }
})
const rows = ref([])
const isLoading = ref(false)
const error = ref('')
const refreshError = ref('')
const valuesFirst = ref(false)
const now = ref(Date.now())
let request
const state = computed(() => props.detail.broadcast_type === 'live'
  ? broadcastStatsState(props.detail.started_at, endedAt.value, rows.value, period.value, now.value)
  : 'none')
const isInterim = computed(() => !isLoading.value && (state.value === 'interim' || state.value === 'late'))
const liveStatsKey = computed(previous => {
  const key = props.detail.route_key
  if (state.value === 'live' || isInterim.value) return key
  if (isLoading.value && endedAt.value && previous === key) return key
  return null
})
const row = computed(() => period.value && dashboard(
  rows.value, [{ ...props.detail, ended_at: endedAt.value }], period.value,
).table[0])
const cards = computed(() => {
  if (isInterim.value) {
    const start = timestamp(props.detail.started_at)
    const duration = timestamp(endedAt.value) - start
    return broadcastStatsCards({ start, duration, status: '집계 전' }, props.detail.view_count, valuesFirst.value)
      .filter(card => !card.type && card.key !== 'updated')
  }
  return broadcastStatsCards(error.value ? null : row.value, props.detail.view_count, valuesFirst.value, isLoading.value)
})
const days = computed(() => period.value ? dailySales(rows.value, period.value) : [])

function onEnded(time) {
  observedEnd.value = { key: props.detail.route_key, start: props.detail.started_at, time }
  emit('ended')
}

async function loadResults(background = false) {
  const query = period.value
  if (!query || document.hidden || request) return
  const controller = new AbortController()
  request = controller
  const { signal } = controller
  try {
    const results = await fetchAllAnalyticsResults(query, signal)
    if (signal.aborted) return
    rows.value = results
    error.value = ''
    refreshError.value = ''
  } catch (cause) {
    if (signal.aborted) return
    if (background && !error.value) refreshError.value = '최신 집계를 불러오지 못했습니다.'
    else error.value = cause.message
  } finally {
    if (request === controller) {
      request = undefined
      isLoading.value = false
    }
  }
}

function cancelRequest() {
  request?.abort()
  request = undefined
}

function onVisibilityChange() {
  if (document.hidden) cancelRequest()
  else {
    now.value = Date.now()
    if (isLoading.value) void loadResults()
  }
}

watch([() => props.detail.started_at, endedAt], () => { now.value = Date.now() })
watch([
  () => period.value?.broadcast_key,
  () => period.value?.start_date,
  () => period.value?.end_date,
], ([key, start, end], [previousKey, previousStart, previousEnd] = []) => {
  cancelRequest()
  // 자정을 넘겨 끝난 방송은 조회 기간만 연장하고 마지막 집계 값을 유지한다.
  if (isInterim.value && !props.endDate && key === previousKey && start === previousStart && end > previousEnd) {
    isLoading.value = false
    void loadResults(true)
    return
  }
  rows.value = []
  error.value = ''
  refreshError.value = ''
  isLoading.value = Boolean(period.value)
  void loadResults()
}, { immediate: true })

watch(isInterim, (enabled, _, onCleanup) => {
  if (!enabled) return
  const timer = window.setInterval(() => {
    now.value = Date.now()
    if (isInterim.value) void loadResults(true)
  }, 60000)
  onCleanup(() => window.clearInterval(timer))
}, { immediate: true })

onMounted(() => document.addEventListener('visibilitychange', onVisibilityChange))
onScopeDispose(() => {
  cancelRequest()
  document.removeEventListener('visibilitychange', onVisibilityChange)
})
</script>

<template>
  <AdminLiveStats v-if="liveStatsKey !== null" :key="liveStatsKey" :route-key="detail.route_key"
                  :ended="Boolean(endedAt)" :pending="isLoading"
                  :late="isInterim && state === 'late' && !error && !refreshError" @ended="onEnded" />
  <section aria-label="집계 통계">
    <div class="stats-heading">
      <h2>집계 통계</h2>
      <label><input v-model="valuesFirst" type="checkbox"> 값 있는 지표 먼저</label>
    </div>
    <p v-if="period" class="ops-muted">{{ formatDate(period.start_date) }} ~ {{ formatDate(period.end_date) }}</p>
    <p class="ops-muted">테스트 결제 포함 · 결제금액은 환불 제외 · 30분마다 집계</p>
    <p v-if="!period" class="ops-muted">방송을 시작하면 통계가 표시됩니다.</p>
    <p v-else-if="isLoading && !isInterim" class="loading-status" role="status">집계 통계를 불러오는 중</p>
    <p v-else-if="error" class="ops-error" role="alert">
      통계 조회 실패 · {{ error }}
      <button class="ops-button" type="button" @click="loadResults(true)">다시 시도</button>
    </p>
    <p v-else-if="!row && !isInterim" class="ops-muted" role="status">선택한 기간에 표시할 방송 통계가 없습니다.</p>
    <p v-if="isInterim && !error && refreshError" class="ops-error" role="status">
      {{ refreshError }}
      <button class="ops-button" type="button" @click="loadResults(true)">다시 시도</button>
    </p>
    <div class="analytics-grid">
      <article v-for="card in cards" :key="card.key" class="ops-source">
        <h3>{{ card.label }}</h3>
        <span v-if="isLoading && !isInterim && card.key !== 'views'" class="skeleton-line skeleton-line--sub" aria-hidden="true" />
        <strong v-else class="metric-value" :class="{ 'is-empty': card.empty }">{{ card.value }}</strong>
      </article>
    </div>
    <AnalyticsDailyChart v-if="!isInterim && !isLoading && !error && row" :days="days" />
  </section>
</template>

<style src="./analytics.css"></style>

<style scoped>
.stats-heading { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
.stats-heading h2 { margin: 0; }
.stats-heading label { font-size: 13px; }
</style>
