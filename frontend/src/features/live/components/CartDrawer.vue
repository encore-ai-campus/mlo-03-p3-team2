<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { readSession } from '../../auth/data/session'
import { useSession } from '../../auth/hooks/useSession'
import { createTestPayment } from '../api/orders'
import AppIcon from '../../../shared/components/AppIcon.vue'
import EmptyState from '../../../shared/components/EmptyState.vue'
import { formatNumber, formatOrderDate } from '../../../shared/format'
import { useBodyClass } from '../../../shared/hooks/useBodyClass'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { useToast } from '../../../shared/hooks/useToast'
import { useShop } from '../hooks/useShop'
import ProductThumb from './ProductThumb.vue'

const route = useRoute()
const {
  isCartOpen,
  memberCart, memberRows, isCartLoading, isCartMutating, cartError, openMemberCart,
  changeMemberQuantity, removeMemberItem, refreshMemberCart,
} = useShop()
const { logout } = useSession()
const { showToast } = useToast()

const paymentStep = ref('cart')
const payment = ref(null)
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
}

function close() {
  isCartOpen.value = false
  resetPayment()
}

function startPayment() {
  if (memberActionsDisabled.value || !memberRows.value.length) return
  payment.value = {
    requestId: crypto.randomUUID(),
    total: memberCart.value.total_amount,
    items: memberRows.value.map(({ key, product, qty, total }) => ({
      key, name: product.name, qty, total,
    })),
  }
  paymentStep.value = 'confirm'
}

async function submitPayment() {
  const current = payment.value
  const token = readSession()?.access_token
  if (!token || isPaymentPending.value) return
  isPaymentPending.value = true
  try {
    const result = await createTestPayment(token, current.requestId, current.total)
    if (readSession()?.access_token !== token) return
    if (result.status === 401) {
      logout()
      close()
      return
    }
    if (!result.ok) {
      if (payment.value === current) {
        showToast(result.status === 404
          ? '지금은 테스트 결제를 사용할 수 없어요.'
          : result.data?.error?.message ?? '요청을 처리하지 못했어요.')
        if (result.data?.error?.code === 'PAYMENT_AMOUNT_CHANGED') {
          resetPayment()
          await refreshMemberCart()
        }
      }
      return
    }
    await refreshMemberCart()
    if (payment.value !== current) return
    const order = result.data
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
    if (payment.value === current) showToast('결과를 확인하지 못했어요. 다시 시도해 주세요.')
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
watch(() => route.path, close)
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
        <div role="status" aria-atomic="true">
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
        <p v-if="isCartLoading" role="status">장바구니를 불러오는 중이에요.</p>
        <p v-if="isCartMutating" role="status">요청을 처리하는 중이에요.</p>
        <div v-if="cartError" role="alert">
          <p>{{ cartError }}</p>
          <button type="button" @click="openMemberCart">다시 조회</button>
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
            {{ formatNumber(payment.total) }}원 결제하기
          </button>
          <button class="btn-login" type="button" :disabled="isPaymentPending" @click="resetPayment">
            장바구니로 돌아가기
          </button>
        </template>
        <template v-else>
          <RouterLink class="btn-order" to="/orders">주문 내역 보기</RouterLink>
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
