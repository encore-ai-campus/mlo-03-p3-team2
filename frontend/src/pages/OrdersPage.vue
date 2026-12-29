<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { readSession } from '../features/auth/data/session'
import { useSession } from '../features/auth/hooks/useSession'
import { fetchOrders } from '../features/live/api/orders'
import EmptyState from '../shared/components/EmptyState.vue'
import { formatNumber } from '../shared/format'

const STATUS_LABELS = {
  pending: '결제 대기',
  paid: '결제 완료',
  cancelled: '주문 취소',
  refunded: '환불 완료',
}
const ORDER_EVENT = {
  paid: { label: '결제 시각', field: 'paid_at' },
  cancelled: { label: '취소 시각', field: 'cancelled_at' },
  refunded: { label: '환불 시각', field: 'refunded_at' },
}
const dateFormat = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short' })
const loginRoute = { path: '/login', query: { returnTo: '/orders' } }
const router = useRouter()
const { user, logout } = useSession()
const orders = ref([])
const status = ref('loading')
const attempt = ref(0)

function formatOrderDate(value) {
  // User DB 연결은 UTC를 사용한다. 오프셋이 없는 주문 시각도 UTC로 읽는다.
  const timestamp = /(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : `${value}Z`
  const date = new Date(timestamp)
  return Number.isNaN(date.getTime()) ? null : dateFormat.format(date)
}

function orderEvent(order) {
  const event = ORDER_EVENT[order.status]
  const timestamp = order[event?.field]
  if (!timestamp) return null
  const formatted = formatOrderDate(timestamp)
  return formatted ? { ...event, timestamp, formatted } : null
}

watch([() => user.value?.login_id, attempt], async (_, __, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  orders.value = []
  status.value = 'loading'

  const token = readSession()?.access_token
  if (!token) {
    await router.replace(loginRoute)
    return
  }

  try {
    const result = await fetchOrders(token, controller.signal)
    if (controller.signal.aborted) return
    const currentToken = readSession()?.access_token
    if (currentToken && currentToken !== token) return
    if (result.status === 401 || !currentToken) {
      logout()
      // 사용자 상태가 아직 초기화되지 않았으면 이 요청에서 직접 이동한다.
      if (!controller.signal.aborted) await router.replace(loginRoute)
      return
    }
    if (!result.ok || !Array.isArray(result.data)) throw new Error()
    orders.value = result.data.map((order) => ({ ...order, event: orderEvent(order) }))
    status.value = 'ready'
  } catch {
    if (!controller.signal.aborted) status.value = 'error'
  }
}, { immediate: true, flush: 'sync' })
</script>

<template>
  <section class="section container orders" aria-labelledby="orders-title">
    <h1 id="orders-title">주문 내역</h1>
    <p v-if="status === 'loading'" role="status">주문 내역을 불러오는 중이에요.</p>
    <div v-else-if="status === 'error'" role="alert">
      <p>주문 내역을 불러오지 못했어요.</p>
      <button class="btn-login" type="button" @click="attempt++">다시 조회</button>
    </div>
    <EmptyState
      v-else-if="!orders.length"
      icon="🛍️"
      title="아직 주문 내역이 없어요"
      description="장바구니에서 주문하면 여기에 표시돼요."
    />
    <article v-for="order in orders" :key="order.id" class="orders__item">
      <header>
        <h2>주문번호 {{ order.order_number }}</h2>
        <p>{{ STATUS_LABELS[order.status] ?? order.status }} · {{ formatNumber(order.total_amount) }}원</p>
        <p>주문 시각 <time :datetime="order.created_at">{{ formatOrderDate(order.created_at) }}</time></p>
        <p v-if="order.event">
          {{ order.event.label }}
          <time :datetime="order.event.timestamp">{{ order.event.formatted }}</time>
        </p>
      </header>
      <ul>
        <li v-for="item in order.items" :key="item.product_id">
          {{ item.product_name_snapshot }} · {{ item.quantity }}개
        </li>
      </ul>
    </article>
  </section>
</template>

<style scoped>
.orders { max-width: 800px; }
.orders h1 { margin-bottom: 20px; font-size: 30px; }
.orders__item { margin-bottom: 12px; padding: 20px; border: 1px solid var(--line); border-radius: 14px; }
.orders__item h2 { overflow-wrap: anywhere; font-size: 16px; }
.orders__item time { color: var(--text-muted); }
.orders__item ul { margin-top: 12px; }

@media (max-width: 767px) {
  .orders h1 { font-size: 24px; }
}
</style>
