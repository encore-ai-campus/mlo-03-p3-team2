<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { fetchAnalyticsResults } from '../api/analytics'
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
const results = ref([])
const nextId = ref(null)
const error = ref('')
const isLoading = ref(false)
let request
const resultHeading = ref(null)
const number = new Intl.NumberFormat('ko-KR')
const dateTime = new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', dateStyle: 'short', timeStyle: 'medium' })
const showSales = computed(() => ['all', 'sales'].includes(applied.value.metric))
const showChat = computed(() => ['all', 'chat'].includes(applied.value.metric))
const showSentiment = computed(() => ['all', 'sentiment'].includes(applied.value.metric))

function count(value, unit) {
  return value === null ? '수집 전' : `${number.format(value)}${unit}`
}

function timestamp(value) {
  if (!value) return '수집 전'
  const date = new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`)
  return `${dateTime.format(date)} KST`
}

function ratio(value, total) {
  return value === null || !total ? '—' : `${(value / total * 100).toFixed(1)}%`
}

async function load(afterId = 0) {
  request?.abort()
  const current = new AbortController()
  request = current
  if (!afterId) {
    applied.value = { ...filters.value, broadcast_key: filters.value.broadcast_key.trim() }
    results.value = []
    nextId.value = null
  }
  isLoading.value = true
  error.value = ''
  try {
    const data = await fetchAnalyticsResults(applied.value, afterId, current.signal)
    if (request === current) {
      results.value = afterId ? [...results.value, ...data.items] : data.items
      nextId.value = data.next_after_id
    }
  } catch (err) {
    if (!current.signal.aborted) error.value = err.message
  } finally {
    if (request === current) isLoading.value = false
  }
}

function openReport(report) {
  filters.value = {
    start_date: report.start_date, end_date: report.end_date,
    broadcast_key: report.broadcast_key || '', metric: report.metric,
  }
  resultHeading.value?.focus()
  load()
}

onMounted(load)
onUnmounted(() => request?.abort())
</script>

<template>
  <section class="ops-panel" aria-labelledby="analytics-heading">
    <div class="ops-panel-heading">
      <h2 id="analytics-heading" ref="resultHeading" tabindex="-1">통계 조회</h2>
    </div>
    <form class="ops-form" @submit.prevent="load()">
      <label>시작일 (KST) <input v-model="filters.start_date" type="date" required :max="filters.end_date"></label>
      <label>종료일 (KST) <input v-model="filters.end_date" type="date" required :min="filters.start_date"></label>
      <label>방송 키 <input v-model="filters.broadcast_key" pattern="[A-Za-z0-9_\-]{1,64}" placeholder="전체 방송"></label>
      <label>지표
        <select v-model="filters.metric">
          <option value="all">전체 지표</option><option value="sales">판매</option>
          <option value="chat">채팅</option><option value="sentiment">채팅 감성 분석</option>
        </select>
      </label>
      <button class="ops-button ops-primary" :disabled="isLoading">조회</button>
    </form>
    <p v-if="isLoading" class="ops-muted" role="status">통계를 불러오는 중…</p>
    <p v-if="error" class="ops-error" role="alert">{{ error }}</p>
    <p v-else-if="!isLoading && !results.length" class="ops-muted">선택한 기간과 방송에 적재된 통계가 없습니다.</p>
    <template v-if="results.length">
      <div v-if="showSales || showChat" class="ops-table-wrap">
        <table class="ops-table">
          <caption>일별 집계 (KST)</caption>
          <thead><tr>
            <th scope="col">집계일</th><th scope="col">방송 키</th>
            <th v-if="showSales" scope="col">확정 판매 수량</th><th v-if="showSales" scope="col">상품 결제 금액</th>
            <th v-if="showChat" scope="col">채팅 수</th><th scope="col">마지막 집계</th>
          </tr></thead>
          <tbody><tr v-for="row in results" :key="row.id">
            <td>{{ row.metric_date }}</td><td>{{ row.broadcast_key }}</td>
            <td v-if="showSales">{{ count(row.sold_quantity, '개') }}</td><td v-if="showSales">{{ count(row.sales_amount, '원') }}</td>
            <td v-if="showChat">{{ count(row.chat_count, '건') }}</td><td>{{ timestamp(row.gold_updated_at) }}</td>
          </tr></tbody>
        </table>
      </div>
      <div v-if="showSentiment" class="ops-table-wrap">
        <table class="ops-table">
          <caption>채팅 감성 분석 (KST)</caption>
          <thead><tr>
            <th scope="col">집계일</th><th scope="col">방송 키</th><th scope="col">분석 완료 / 전체</th>
            <th scope="col">긍정</th><th scope="col">중립</th><th scope="col">부정</th>
            <th scope="col">모델 · 버전</th><th scope="col">모델 실행</th>
          </tr></thead>
          <tbody><tr v-for="row in results" :key="row.id">
            <td>{{ row.metric_date }}</td><td>{{ row.broadcast_key }}</td>
            <td>{{ row.analyzed_chat_count === null ? '수집 전' : `${count(row.analyzed_chat_count, '건')} / ${count(row.total_chat_count, '건')}` }}</td>
            <td>{{ ratio(row.positive_count, row.analyzed_chat_count) }}</td><td>{{ ratio(row.neutral_count, row.analyzed_chat_count) }}</td>
            <td>{{ ratio(row.negative_count, row.analyzed_chat_count) }}</td>
            <td>{{ row.model_name ? `${row.model_name} · ${row.model_version || '버전 미제공'}` : '수집 전' }}</td>
            <td>{{ timestamp(row.model_run_at) }}</td>
          </tr></tbody>
        </table>
      </div>
      <button v-if="nextId !== null" class="ops-button" type="button" :disabled="isLoading" @click="load(nextId)">통계 더 보기</button>
    </template>
  </section>
  <AdminSavedItems kind="reports" :defaults="filters" @open-report="openReport" />
</template>
