<script setup>
import { onMounted, onScopeDispose, ref } from 'vue'
import { useRouter } from 'vue-router'
import { readSession } from '../../auth/data/session'
import { useSession } from '../../auth/hooks/useSession'
import { fetchDashboard } from '../api/dashboard'

const router = useRouter()
const { logout } = useSession()
const metrics = ref(null)
const loading = ref(true)
const error = ref('')
const controller = new AbortController()
const refreshInterval = 2000
let refreshTimer
let requestInFlight = false
const number = new Intl.NumberFormat('ko-KR')
const fields = {
  product_count: '상품', broadcast_count: '방송', chat_count: '채팅', like_count: '좋아요',
  order_count: '전체 주문', paid_order_count: '결제 주문 수', paid_order_amount: '결제금액(환불 제외)',
}

function requireLogin() {
  logout()
  router.replace({ name: 'admin-login' })
}

async function load() {
  if (requestInFlight) return
  const session = readSession()
  if (!session) return requireLogin()
  requestInFlight = true
  loading.value = !metrics.value
  error.value = ''
  try {
    const { ok, status, data } = await fetchDashboard(session.access_token, controller.signal)
    if (controller.signal.aborted) return
    if (status === 401 || status === 403) return requireLogin()
    if (!ok) throw new Error('대시보드를 불러오지 못했습니다.')
    metrics.value = Object.keys(fields).every(key => Number.isFinite(data?.[key])) ? data : null
  } catch {
    if (!controller.signal.aborted) error.value = '대시보드를 불러오지 못했습니다.'
  } finally {
    loading.value = false
    requestInFlight = false
  }
}

onMounted(() => {
  void load()
  refreshTimer = window.setInterval(() => void load(), refreshInterval)
})
onScopeDispose(() => {
  controller.abort()
  window.clearInterval(refreshTimer)
})
</script>

<template>
  <section class="dashboard" aria-labelledby="dashboard-title">
    <h2 id="dashboard-title">운영 대시보드</h2>
    <p v-if="error && !metrics" role="alert">{{ error }} <button type="button" @click="load">다시 시도</button></p>
    <dl v-else-if="metrics || loading" :class="{ 'is-skeleton': !metrics }" :aria-hidden="!metrics">
      <div v-for="(label, key) in fields" :key="key">
        <dt>{{ label }}</dt>
        <dd class="skeleton-text" :class="{ 'is-empty': metrics?.[key] === 0 }">{{ number.format(metrics?.[key] ?? 0) }}{{ key === 'paid_order_amount' ? '원' : '건' }}</dd>
      </div>
    </dl>
    <p v-else>표시할 지표가 없습니다.</p>
    <template v-if="loading && !metrics">
      <span class="loading-status" role="status">지표를 불러오는 중</span>
      <p class="event-lag" aria-hidden="true"><span class="skeleton-line">&nbsp;</span></p>
    </template>
    <p v-if="error && metrics" class="refresh-error" role="status">최신 지표 갱신 실패: {{ error }}</p>
    <p v-if="metrics && metrics.last_event_lag_ms == null" class="event-lag">새 데이터를 기다리는 중</p>
    <p v-else-if="metrics" class="event-lag">데이터 반영 지연 {{ number.format(metrics.last_event_lag_ms) }}ms</p>
  </section>
</template>

<style scoped>
.dashboard { margin-bottom: 24px; padding: 20px; background: #fff; border: 1px solid var(--line); border-radius: 15px; }
h2 { margin: 0 0 12px; font-size: 18px; }
dl { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 12px; margin: 0; }
dl div { padding: 12px; background: var(--bg-soft); border-radius: 8px; }
dt { color: var(--text-2); font-size: 13px; }
dd { margin: 4px 0 0; font-size: 20px; font-weight: 700; color: var(--text); }
dd.is-empty { color: var(--text-empty); }
.event-lag { margin: 12px 0 0; color: var(--text-muted); font-size: 12px; }
.event-lag .skeleton-line { width: 140px; }
.refresh-error { margin: 8px 0 0; color: var(--danger); font-size: 12px; }
</style>
