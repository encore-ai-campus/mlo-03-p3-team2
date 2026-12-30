<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { readSession } from '../features/auth/data/session'
import { useSession } from '../features/auth/hooks/useSession'
import { changeOrderStatus, fetchOrders } from '../features/live/api/orders'
import EmptyState from '../shared/components/EmptyState.vue'
import { formatNumber, formatOrderDate } from '../shared/format'

const STATUS_LABELS = {
  pending: '결제 대기',
  paid: '결제 완료 · 배송 준비 중',
  cancelled: '주문 취소 완료',
  refunded: '취소·환불 완료',
}
const loginRoute = { path: '/login', query: { returnTo: '/orders' } }
const router = useRouter()
const { user, logout } = useSession()
const orders = ref([])
const status = ref('loading')
const attempt = ref(0)

const confirmingId = ref(null)
const isCancelling = ref(false)
const cancelError = ref('')
let controller

function cancelAction(order) {
  if (order.status === 'pending') return 'cancellations'
  if (order.status === 'paid' && order.payment_kind === 'test') return 'refunds'
  return null
}

function confirmCancel(id) {
  confirmingId.value = id
  cancelError.value = ''
}

async function cancelOrder(order) {
  const action = cancelAction(order)
  if (!action || isCancelling.value) return
  const token = readSession()?.access_token
  if (!token) return router.replace(loginRoute)

  const signal = controller.signal
  const isCurrent = () => !signal.aborted && readSession()?.access_token === token
  const fallback = '취소하지 못했어요. 다시 시도해 주세요.'
  isCancelling.value = true
  cancelError.value = ''
  try {
    const result = await changeOrderStatus(token, order.id, action)
    if (!isCurrent()) return
    if (result.status === 401) {
      logout()
      if (!signal.aborted) await router.replace(loginRoute)
      return
    }
    if (!result.ok || result.data?.id !== order.id) {
      cancelError.value = result.data?.error?.message || fallback
      return
    }
    orders.value = orders.value.map(item => item.id === order.id ? result.data : item)
    confirmCancel(null)
  } catch {
    if (isCurrent()) cancelError.value = fallback
  } finally {
    if (!signal.aborted) isCancelling.value = false
  }
}

watch([() => user.value?.login_id, attempt], async (_, __, onCleanup) => {
  controller = new AbortController()
  const { signal } = controller
  onCleanup(() => controller.abort())
  confirmCancel(null)
  isCancelling.value = false
  orders.value = []
  status.value = 'loading'

  const token = readSession()?.access_token
  if (!token) {
    await router.replace(loginRoute)
    return
  }

  try {
    const result = await fetchOrders(token, signal)
    if (signal.aborted) return
    const currentToken = readSession()?.access_token
    if (currentToken && currentToken !== token) return
    if (result.status === 401 || !currentToken) {
      logout()
      // 사용자 상태가 아직 초기화되지 않았으면 이 요청에서 직접 이동한다.
      if (!signal.aborted) await router.replace(loginRoute)
      return
    }
    if (!result.ok || !Array.isArray(result.data)) throw new Error()
    orders.value = result.data
    status.value = 'ready'
  } catch {
    if (!signal.aborted) status.value = 'error'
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
        <p v-if="order.paid_at">
          결제 시각 <time :datetime="order.paid_at">{{ formatOrderDate(order.paid_at) }}</time>
        </p>
        <p v-if="order.cancelled_at">
          취소 시각 <time :datetime="order.cancelled_at">{{ formatOrderDate(order.cancelled_at) }}</time>
        </p>
        <p v-if="order.refunded_at">
          취소·환불 시각 <time :datetime="order.refunded_at">{{ formatOrderDate(order.refunded_at) }}</time>
        </p>
        <small v-if="order.payment_kind === 'test'">테스트 결제</small>
      </header>
      <ul>
        <li v-for="item in order.items" :key="item.product_id">
          {{ item.product_name_snapshot }} · {{ item.quantity }}개
        </li>
      </ul>
      <div v-if="cancelAction(order)" class="orders__actions">
        <template v-if="confirmingId === order.id">
          <p>주문을 취소할까요?</p>
          <p v-if="order.status === 'paid'">취소하면 바로 환불 처리돼요.</p>
          <p v-if="cancelError" role="alert">{{ cancelError }}</p>
          <button class="btn-login" type="button" :disabled="isCancelling" @click="cancelOrder(order)">
            주문 취소하기
          </button>
          <button class="btn-login" type="button" :disabled="isCancelling" @click="confirmCancel(null)">
            돌아가기
          </button>
        </template>
        <button v-else class="btn-login" type="button" :disabled="isCancelling" @click="confirmCancel(order.id)">
          주문 취소
        </button>
      </div>
    </article>
  </section>
</template>

<style scoped>
.orders { max-width: 800px; }
.orders h1 { margin-bottom: 20px; font-size: 30px; }
.orders__item { margin-bottom: 12px; padding: 20px; border: 1px solid var(--line); border-radius: 14px; }
.orders__item { overflow-wrap: anywhere; }
.orders__actions { margin-top: 12px; display: flex; flex-wrap: wrap; gap: 8px; }
.orders__actions p { width: 100%; }
.orders__actions .btn-login { margin-left: 0; }
.orders__actions button:disabled { opacity: .55; }
.orders__item small { color: var(--text-muted); }
.orders__item h2 { font-size: 16px; }
.orders__item time { color: var(--text-muted); }
.orders__item ul { margin-top: 12px; }

@media (max-width: 767px) {
  .orders h1 { font-size: 24px; }
}
</style>
