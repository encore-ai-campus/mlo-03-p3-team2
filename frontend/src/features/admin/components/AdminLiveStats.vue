<script setup>
import { computed, onMounted, onScopeDispose, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { readSession } from '../../auth/data/session'
import { expireSession } from '../../auth/hooks/useAdminSession'
import { fetchBroadcastList } from '../api/console'
import { fetchRealtimeBroadcasts } from '../api/dashboard'
import { format, isEmptyMetric } from '../data/analyticsMetrics.js'

const props = defineProps({ routeKey: { type: String, required: true }, ended: Boolean, pending: Boolean, late: Boolean })
const emit = defineEmits(['ended'])
const router = useRouter()
const broadcast = ref(null)
const isEmpty = ref(false)
const viewers = ref(new Map())
const loading = ref(true)
const error = ref('')
const controller = new AbortController()
let statsTimer
let viewersTimer
let statsInFlight = false
let viewersInFlight = false
let hasEmittedEnd = false
const viewerCount = computed(() => viewers.value.get(props.routeKey))
const metrics = [
  { label: '동시 시청자 수', key: 'viewers', unit: '명' },
  { label: '채팅 수', key: 'chat_count', unit: '건' },
  { label: '좋아요 수', key: 'like_count', unit: '개' },
  { label: '결제 주문 수', key: 'paid_order_count', unit: '건' },
  { label: '결제 상품 수', key: 'sold_quantity', unit: '개' },
  { label: '결제금액', key: 'sales_amount', unit: '원' },
]
const visibleMetrics = computed(() => props.ended ? metrics.slice(1) : metrics)

function requireLogin() {
  return expireSession(router)
}

async function loadStats() {
  if (document.hidden || statsInFlight) return
  const session = readSession()
  if (!session) return requireLogin()
  statsInFlight = true
  loading.value = !broadcast.value && !isEmpty.value
  try {
    const { ok, status, data } = await fetchRealtimeBroadcasts(session.access_token, controller.signal, props.routeKey)
    if (controller.signal.aborted) return
    if (status === 401 || status === 403) {
      if (session.access_token === readSession()?.access_token) return requireLogin()
      return
    }
    if (!ok || !Array.isArray(data?.items)) throw new Error()
    const item = data.items.find(item => item.route_key === props.routeKey)
    isEmpty.value = !item
    if (item || !props.ended) broadcast.value = item ?? null
    error.value = ''
    if (item?.ended_at && !hasEmittedEnd) {
      hasEmittedEnd = true
      emit('ended', item.ended_at)
    }
  } catch {
    if (!controller.signal.aborted) error.value = '방송 통계를 불러오지 못했습니다.'
  } finally {
    loading.value = false
    statsInFlight = false
  }
}

async function loadViewers() {
  if (document.hidden || props.ended || viewersInFlight) return
  viewersInFlight = true
  try {
    const items = await fetchBroadcastList('live', controller.signal)
    if (controller.signal.aborted) return
    viewers.value = new Map(items.map(item => [item.route_key, item.viewer_count]))
  } catch {
    if (!controller.signal.aborted) viewers.value = new Map()
  } finally {
    viewersInFlight = false
  }
}

onMounted(() => watch(() => props.ended, (ended, previous) => {
  window.clearInterval(statsTimer)
  window.clearInterval(viewersTimer)
  if (previous === undefined) void loadStats()
  statsTimer = window.setInterval(loadStats, ended ? 60000 : 5000)
  if (ended) return
  void loadViewers()
  viewersTimer = window.setInterval(loadViewers, 10000)
}, { immediate: true }))
onScopeDispose(() => {
  controller.abort()
  window.clearInterval(statsTimer)
  window.clearInterval(viewersTimer)
})
</script>

<template>
  <section class="live-stats" aria-labelledby="live-stats-title">
    <h2 id="live-stats-title">
      {{ ended ? '종료 시점 통계' : '실시간 통계' }}{{ ended && !pending ? ' · 집계 전' : '' }}
    </h2>
    <p class="ops-muted">
      {{ ended ? '환불과 늦게 들어온 주문에 따라 집계 값과 다를 수 있습니다.' : '방송 시작부터 지금까지 · 5초마다 갱신' }}
      · 테스트 결제 포함 · 결제 주문 수는 환불 포함, 결제금액·결제 상품 수는 환불 제외
    </p>
    <p v-if="late" class="ops-muted" role="status">집계가 늦어지고 있습니다.</p>
    <p v-if="error && !broadcast && !loading" class="ops-error" role="alert">
      {{ error }} <button class="ops-button" type="button" @click="loadStats">다시 시도</button>
    </p>
    <p v-if="error && broadcast" class="refresh-error" role="status">
      최신 통계 갱신에 실패했습니다. 마지막으로 불러온 값을 표시합니다.
    </p>
    <span v-if="loading" class="loading-status" role="status">방송 통계를 불러오는 중</span>
    <div v-if="loading || broadcast" class="analytics-grid" :aria-hidden="loading">
      <article v-for="{ label, key, unit } in visibleMetrics" :key="key" class="ops-source">
        <h3>{{ label }}</h3>
        <span v-if="loading" class="skeleton-line skeleton-line--sub" />
        <strong v-else-if="key === 'viewers'" class="metric-value"
                :class="{ 'is-empty': !Number.isFinite(viewerCount) || isEmptyMetric(viewerCount) }">
          {{ Number.isFinite(viewerCount) ? format(viewerCount, unit) : '—' }}
        </strong>
        <strong v-else class="metric-value" :class="{ 'is-empty': isEmptyMetric(broadcast[key]) }">
          {{ format(broadcast[key], unit) }}
        </strong>
      </article>
    </div>
    <p v-if="isEmpty && !error" class="ops-muted" role="status">
      <template v-if="broadcast">마지막으로 불러온 통계를 표시합니다.</template>
      <template v-else-if="ended">종료 시점 통계를 아직 불러올 수 없습니다. 집계가 완료되면 집계 값이 표시됩니다.</template>
      <template v-else>실시간 값이 아직 없습니다.</template>
    </p>
  </section>
</template>

<style scoped>
.live-stats { margin-bottom: 24px; }
.refresh-error { margin: 0 0 8px; color: var(--danger); font-size: 12px; }
</style>
