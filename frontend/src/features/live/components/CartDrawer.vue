<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { readSession } from '../../auth/data/session'
import { useSession } from '../../auth/hooks/useSession'
import { createTestPayment } from '../api/orders'
import AppIcon from '../../../shared/components/AppIcon.vue'
import EmptyState from '../../../shared/components/EmptyState.vue'
import { queryText } from '../../../shared/query'
import { changeQuery, closeOverlay } from '../../../shared/routeState'
import { formatNumber, formatOrderDate } from '../../../shared/format'
import { useBodyClass } from '../../../shared/hooks/useBodyClass'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { useToast } from '../../../shared/hooks/useToast'
import { useShop } from '../hooks/useShop'
import ProductThumb from './ProductThumb.vue'

const route = useRoute()
const router = useRouter()
const isAuthPage = computed(() => ['/login', '/signup'].includes(route.path))
const hasCartQuery = computed(() => queryText(route.query.cart) === '1')
const {
  isCartOpen,
  memberCart, memberRows, isCartLoading, isCartMutating, cartError, openMemberCart,
  changeMemberQuantity, removeMemberItem, refreshMemberCart,
  recordPurchasedProducts,
} = useShop()
const { user, logout } = useSession()
const { showToast } = useToast()

const paymentStep = ref('cart')
const payment = ref(null)
const paymentError = ref(null)
const stepTitle = ref(null)
const headers = { cart: '장바구니', confirm: '결제하기', paid: '결제 완료' }

watch(paymentStep, () => {
  if (isCartOpen.value) stepTitle.value?.focus()
}, { flush: 'post' })

const isPaymentPending = ref(false)
const memberActionsDisabled = computed(() => (
  isCartLoading.value || isCartMutating.value || isPaymentPending.value || Boolean(cartError.value)
))

function resetPayment() {
  paymentStep.value = 'cart'
  payment.value = null
  paymentError.value = null
}

function close() {
  isCartOpen.value = false
  resetPayment()
}

function startPayment() {
  if (memberActionsDisabled.value || !memberRows.value.length) return
  paymentError.value = null
  payment.value = {
    requestId: crypto.randomUUID(),
    total: memberCart.value.total_amount,
    items: memberRows.value.map(({ key, product, qty, total }) => ({
      key, name: product.name, qty, total,
    })),
  }
  paymentStep.value = 'confirm'
}

function paymentReason(status, error) {
  if (status === 404) return '지금은 테스트 결제를 사용할 수 없어요.'
  if (status >= 500 && status < 600) return '서버에 문제가 생겼어요. 잠시 후 다시 시도해 주세요.'
  return error?.message || '요청을 처리하지 못했어요.'
}

async function submitPayment() {
  const current = payment.value
  const token = readSession()?.access_token
  if (!token || isPaymentPending.value) return
  isPaymentPending.value = true
  paymentError.value = null
  try {
    const result = await createTestPayment(token, current.requestId, current.total)
    if (readSession()?.access_token !== token) return
    if (result.status === 401) {
      logout()
      close()
      return
    }
    // 중간 서버 오류는 결제가 됐는지 알 수 없으므로 연결 끊김과 같게 안내한다.
    if (result.status >= 502) throw new Error()
    if (!result.ok) {
      if (payment.value !== current) return
      const error = result.data?.error
      const reason = paymentReason(result.status, error)
      if (error?.code === 'PAYMENT_AMOUNT_CHANGED' || error?.code === 'EMPTY_CART') {
        resetPayment()
        showToast(reason)
        await refreshMemberCart()
        return
      }
      paymentError.value = { title: '결제가 완료되지 않았어요', reason, cartUnchanged: true }
      return
    }
    const order = result.data
    recordPurchasedProducts(order.items)
    await refreshMemberCart()
    if (payment.value !== current) return
    payment.value = {
      paidAt: order.paid_at,
      total: order.total_amount,
      items: order.items.map((item) => ({
        key: item.product_id,
        name: item.product_name_snapshot,
        qty: item.quantity,
        total: Math.round(item.list_price_snapshot * (100 - item.discount_rate_snapshot) / 1000)
          * 10 * item.quantity,
      })),
    }
    paymentStep.value = 'paid'
  } catch {
    if (payment.value !== current) return
    paymentError.value = {
      title: '결제 결과를 확인하지 못했어요',
      reason: '다시 시도해도 중복 결제되지 않아요.',
      cartUnchanged: false,
    }
  } finally {
    isPaymentPending.value = false
  }
}

useBodyClass('no-scroll', isCartOpen)
useBodyClass('cart-open', isCartOpen)
useEventListener(() => document, 'keydown', (event) => {
  if (event.key !== 'Escape' || !isCartOpen.value) return
  event.preventDefault() // 플레이어까지 함께 닫히지 않게 한다.
  close()
})
watch([() => route.path, hasCartQuery, () => user.value?.login_id], ([path], [previousPath]) => {
  if (previousPath && path !== previousPath) close()
  if (isAuthPage.value || !hasCartQuery.value) {
    close()
  } else if (!readSession()) {
    close()
    changeQuery(router, { cart: null }, { replace: true })
  } else if (!isCartOpen.value) {
    openMemberCart()
  }
}, { immediate: true })

// 주소와 세션에서 창 상태를 복원한 뒤에만 창에서 시작한 변경을 주소에 반영한다.
watch(isCartOpen, (open) => {
  if (isAuthPage.value || !readSession()) return
  if (open && !hasCartQuery.value) changeQuery(router, { cart: '1' }, { overlay: true })
  if (!open && hasCartQuery.value) closeOverlay(router, ['cart'])
}, { flush: 'post' })
watch(isCartOpen, (open) => { if (!open) resetPayment() }, { flush: 'sync' })
</script>

<template>
  <div class="drawer" :class="{ 'is-open': isCartOpen }" :aria-hidden="!isCartOpen">
    <div class="drawer__dim" @click="close" />
    <aside class="drawer__panel" role="dialog" aria-label="장바구니">
      <header class="drawer__head">
        <h2 ref="stepTitle" tabindex="-1">{{ headers[paymentStep] }}</h2>
        <button class="icon-btn" type="button" aria-label="닫기" @click="close">
          <AppIcon name="close" boxed />
        </button>
      </header>
      <div v-if="payment" class="drawer__body payment">
        <div v-if="paymentError" role="alert">
          <h3>{{ paymentError.title }}</h3>
          <p>{{ paymentError.reason }}</p>
          <p v-if="paymentError.cartUnchanged">장바구니 상품은 그대로 있어요.</p>
        </div>
        <div v-else role="status" aria-atomic="true">
          <h3 v-if="isPaymentPending">결제를 처리하고 있어요.</h3>
          <h3 v-else-if="paymentStep === 'confirm'">결제 내용을 확인해 주세요</h3>
          <h3 v-else>결제가 완료되었습니다</h3>
        </div>
        <span v-if="paymentStep === 'paid'" class="payment__badge">배송 준비 중</span>
        <p v-if="payment.paidAt">
          결제 시각 <time :datetime="payment.paidAt">{{ formatOrderDate(payment.paidAt) }}</time>
        </p>
        <p class="payment__notice">테스트 결제예요. 실제로 청구되지 않아요.</p>
        <ul class="payment__items" aria-label="결제 상품">
          <li v-for="item in payment.items" :key="item.key" class="citem">
            <div class="citem__info">
              <p class="citem__name">{{ item.name }}</p>
              <p>수량 {{ item.qty }}개 · {{ formatNumber(item.total) }}원</p>
            </div>
          </li>
        </ul>
        <p>결제 금액 <strong>{{ formatNumber(payment.total) }}원</strong></p>
      </div>
      <div v-else class="drawer__body">
        <template v-if="isCartLoading">
          <span class="loading-status" role="status">장바구니를 불러오는 중이에요.</span>
          <template v-if="!memberCart">
            <div v-for="n in 3" :key="n" class="citem" aria-hidden="true">
              <span class="citem__thumb skeleton-box" />
              <div class="citem__info">
                <span class="skeleton-line skeleton-line--title" />
                <span class="skeleton-line skeleton-line--sub" />
              </div>
            </div>
          </template>
        </template>
        <p v-if="isCartMutating" role="status">요청을 처리하는 중이에요.</p>
        <div v-if="cartError" role="alert">
          <p>{{ cartError }}</p>
          <button type="button" @click="refreshMemberCart">다시 조회</button>
        </div>
        <EmptyState
          v-if="!memberRows.length && !memberActionsDisabled"
          icon="🛍️"
          title="장바구니가 비어 있어요"
          description="라이브에서 마음에 드는 상품을 담아보세요"
        />
        <div v-for="row in memberRows" :key="row.key" class="citem">
          <span class="citem__thumb"><ProductThumb :product="row.product" /></span>
          <div class="citem__info">
            <p class="citem__name">{{ row.product.name }}</p>
            <p class="citem__price">
              <b>{{ formatNumber(row.total) }}원</b>
            </p>
            <div class="qty">
              <button
                type="button"
                aria-label="수량 빼기"
                :disabled="memberActionsDisabled || (row.qty <= 1)"
                @click="changeMemberQuantity(row.key, -1)"
              >
                −
              </button>
              <span>{{ row.qty }}</span>
              <button
                type="button"
                aria-label="수량 더하기"
                :disabled="memberActionsDisabled || (row.qty >= 99)"
                @click="changeMemberQuantity(row.key, 1)"
              >
                +
              </button>
            </div>
          </div>
          <button
            class="citem__del"
            type="button"
            aria-label="삭제"
            :disabled="memberActionsDisabled"
            @click="removeMemberItem(row.key)"
          >
            <AppIcon name="close" />
          </button>
        </div>
      </div>
      <footer v-if="payment" class="drawer__foot payment__actions">
        <template v-if="paymentStep === 'confirm'">
          <button class="btn-order" type="button" :disabled="isPaymentPending" @click="submitPayment">
            {{ paymentError ? '다시 결제하기' : formatNumber(payment.total) + '원 결제하기' }}
          </button>
        </template>
        <template v-else>
          <RouterLink class="btn-order" :to="{ path: '/orders', state: { overlayFrom: null, playerFrom: null } }" replace>결제내역 확인하기</RouterLink>
          <button class="btn-login" type="button" @click="close">
            {{ route.path.startsWith('/live/') ? '계속 시청하기' : '계속 쇼핑하기' }}
          </button>
        </template>
      </footer>
      <footer v-else-if="memberCart?.items.length" class="drawer__foot">
        <dl class="sum">
          <div><dt>상품 금액</dt><dd>{{ formatNumber(memberCart.subtotal) }}원</dd></div>
          <div><dt>배송비</dt><dd>{{ formatNumber(memberCart.shipping_fee) }}원</dd></div>
          <div><dt>합계</dt><dd>{{ formatNumber(memberCart.total_amount) }}원</dd></div>
        </dl>
        <button class="btn-order" type="button" :disabled="memberActionsDisabled" @click="startPayment">
          {{ formatNumber(memberCart.total_amount) }}원 결제하기
        </button>
      </footer>
    </aside>
  </div>
</template>

<style scoped>
.btn-order:disabled { opacity: .55; cursor: default; }
.payment { padding-top: 18px; overflow-wrap: anywhere; }
.payment__badge { display: inline-block; margin: 8px 0; padding: 4px 10px; border-radius: var(--radius); background: var(--bg-soft); font-weight: 700; }
.payment__notice { margin-top: 12px; padding-left: 10px; border-left: 3px solid var(--brand); color: var(--text-2); font-size: 13px; }
.payment__items { list-style: none; margin: 12px 0; padding: 0; }
.payment__actions { display: grid; gap: 8px; }
.payment__actions .btn-order { display: grid; place-items: center; margin-top: 0; }
.payment__actions .btn-login { margin-left: 0; width: 100%; height: 44px; }
</style>
