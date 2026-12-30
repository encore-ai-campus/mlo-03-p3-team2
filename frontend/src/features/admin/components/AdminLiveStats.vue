<script setup>
import { computed, onMounted, onScopeDispose, ref } from 'vue'
import { useRouter } from 'vue-router'
import { readSession } from '../../auth/data/session'
import { useSession } from '../../auth/hooks/useSession'
import { fetchBroadcastList } from '../api/console'
import { fetchRealtimeBroadcasts } from '../api/dashboard'
import { format, isEmptyMetric } from '../data/analyticsMetrics.js'

const props = defineProps({ routeKey: { type: String, required: true } })
const router = useRouter()
const { logout } = useSession()
const broadcasts = ref(null)
const viewers = ref(new Map())
const loading = ref(true)
const error = ref('')
const controller = new AbortController()
let statsTimer
let viewersTimer
let statsInFlight = false
let viewersInFlight = false
const broadcast = computed(() => broadcasts.value?.find(item => item.route_key === props.routeKey))
const viewerCount = computed(() => viewers.value.get(props.routeKey))
const metrics = [
  { label: '현재 시청자', key: 'viewers', unit: '명' },
  { label: '채팅', key: 'chat_count', unit: '건' },
  { label: '좋아요', key: 'like_count', unit: '명' },
  { label: '결제 주문', key: 'paid_order_count', unit: '건' },
  { label: '판매 수량', key: 'sold_quantity', unit: '개' },
  { label: '결제 금액', key: 'sales_amount', unit: '원' },
]

function requireLogin() {
  logout()
  router.replace({ name: 'admin-login' })
}

async function loadStats() {
  if (document.hidden || statsInFlight) return
  const session = readSession()
  if (!session) return requireLogin()
  statsInFlight = true
  loading.value = broadcasts.value === null
  try {
    const { ok, status, data } = await fetchRealtimeBroadcasts(session.access_token, controller.signal)
    if (controller.signal.aborted) return
    if (status === 401 || status === 403) return requireLogin()
    if (!ok || !Array.isArray(data?.items)) throw new Error()
    broadcasts.value = data.items
    error.value = ''
  } catch {
    if (!controller.signal.aborted) error.value = '방송 통계를 불러오지 못했습니다.'
  } finally {
    loading.value = false
    statsInFlight = false
  }
}

async function loadViewers() {
  if (document.hidden || viewersInFlight) return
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

onMounted(() => {
  void loadStats()
  void loadViewers()
  statsTimer = window.setInterval(loadStats, 5000)
  viewersTimer = window.setInterval(loadViewers, 10000)
})
onScopeDispose(() => {
  controller.abort()
  window.clearInterval(statsTimer)
  window.clearInterval(viewersTimer)
})
</script>

<template>
  <section class="live-stats" aria-labelledby="live-stats-title">
    <h2 id="live-stats-title">실시간 통계</h2>
    <p class="ops-muted">방송 시작부터 지금까지 · 5초마다 갱신 · 테스트 결제 포함 · 환불 제외</p>
    <p v-if="error && broadcasts === null && !loading" class="ops-error" role="alert">
      {{ error }} <button class="ops-button" type="button" @click="loadStats">다시 시도</button>
    </p>
    <p v-if="error && broadcasts !== null" class="refresh-error" role="status">
      최신 통계 갱신에 실패했습니다. 마지막으로 불러온 값을 표시합니다.
    </p>
    <span v-if="loading" class="loading-status" role="status">방송 통계를 불러오는 중</span>
    <div v-if="loading || broadcast" class="analytics-grid" :aria-hidden="loading">
      <article v-for="{ label, key, unit } in metrics" :key="key" class="ops-source">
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
    <p v-else-if="broadcasts !== null" class="ops-muted" role="status">실시간 값이 아직 없습니다.</p>
  </section>
</template>

<style scoped>
.live-stats { margin-bottom: 24px; }
.refresh-error { margin: 0 0 8px; color: var(--danger); font-size: 12px; }
</style>
