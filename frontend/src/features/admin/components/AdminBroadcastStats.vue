<script setup>
import { computed, ref, watch } from 'vue'
import { fetchAllAnalyticsResults } from '../api/analytics.js'
import { broadcastCell, broadcastColumns, dashboard, dailySales, format, kstDate, timestamp } from '../data/analyticsMetrics.js'
import AdminLiveStats from './AdminLiveStats.vue'
import AnalyticsDailyChart from './AnalyticsDailyChart.vue'

const props = defineProps({
  detail: { type: Object, required: true },
  startDate: String,
  endDate: String,
})

const columns = broadcastColumns.filter(column => column.key !== 'title')
const period = computed(() => {
  const start = timestamp(props.detail.started_at)
  if (start === null) return null
  return {
    broadcast_key: props.detail.route_key,
    start_date: props.startDate || kstDate(start),
    end_date: props.endDate || kstDate(Date.now()),
  }
})
const isLive = computed(() => props.detail.broadcast_type === 'live' &&
  props.detail.started_at && !props.detail.ended_at)
const rows = ref([])
const isLoading = ref(false)
const error = ref('')
const retry = ref(0)
const row = computed(() => period.value && dashboard(rows.value, [props.detail], period.value).table[0])
const days = computed(() => period.value ? dailySales(rows.value, period.value) : [])

watch([period, retry], async ([query], _, onCleanup) => {
  rows.value = []
  error.value = ''
  isLoading.value = Boolean(query)
  if (!query) return

  const controller = new AbortController()
  const { signal } = controller
  onCleanup(() => controller.abort())
  try {
    const results = await fetchAllAnalyticsResults(query, signal)
    if (!signal.aborted) rows.value = results
  } catch (cause) {
    if (!signal.aborted) error.value = cause.message
  } finally {
    if (!signal.aborted) isLoading.value = false
  }
}, { immediate: true })
</script>

<template>
  <AdminLiveStats v-if="isLive" :key="detail.route_key" :route-key="detail.route_key" />
  <section aria-label="집계 통계">
    <h2>집계 통계</h2>
    <p v-if="period" class="ops-muted">{{ period.start_date }} ~ {{ period.end_date }} (KST)</p>
    <p class="ops-muted">테스트 결제 포함 · 결제금액은 환불 제외 · 30분마다 집계</p>
    <p v-if="!period" class="ops-muted">방송을 시작하면 통계가 표시됩니다.</p>
    <p v-else-if="isLoading" class="loading-status" role="status">집계 통계를 불러오는 중</p>
    <p v-else-if="error" class="ops-error" role="alert">
      통계 조회 실패 · {{ error }}
      <button class="ops-button" type="button" @click="retry++">다시 시도</button>
    </p>
    <p v-else-if="!row" class="ops-muted" role="status">선택한 기간에 표시할 방송 통계가 없습니다.</p>
    <div class="analytics-grid">
      <template v-if="isLoading || (!error && row)">
        <article v-for="column in columns" :key="column.key" class="ops-source">
          <h3>{{ column.label }}</h3>
          <span v-if="isLoading" class="skeleton-line skeleton-line--sub" aria-hidden="true" />
          <strong v-else>{{ broadcastCell(row, column) }}</strong>
        </article>
      </template>
      <article class="ops-source">
        <h3>누적 조회 수</h3>
        <strong>{{ format(detail.view_count, '회') }}</strong>
      </article>
    </div>
    <AnalyticsDailyChart v-if="!isLoading && !error && row" :days="days" />
  </section>
</template>

<style src="./analytics.css"></style>
