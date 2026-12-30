<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { readSession } from '../../auth/data/session'
import { useSession } from '../../auth/hooks/useSession'
import { changeOrderStatus, createTestPayment } from '../api/orders'
import AppIcon from '../../../shared/components/AppIcon.vue'
import EmptyState from '../../../shared/components/EmptyState.vue'
import { formatNumber } from '../../../shared/format'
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
  const isRefund = paymentStep.value === 'paid'
  isPaymentPending.value = true
  try {
    const result = isRefund
      ? await changeOrderStatus(token, current.orderId, 'refunds')
      : await createTestPayment(token, current.requestId, current.total)
    if (readSession()?.access_token !== token) return
    if (result.status === 401) {
      logout()
      close()
      return
    }
    if (!result.ok) {
      if (payment.value === current) {
        showToast(result.data?.error?.message ?? '요청을 처리하지 못했어요.')
        if (result.data?.error?.code === 'PAYMENT_AMOUNT_CHANGED') {
          resetPayment()
          await refreshMemberCart()
        }
      }
      return
    }
    if (!isRefund) await refreshMemberCart()
    if (payment.value !== current) return
    const order = result.data
    payment.value = {
      orderId: order.id,
      total: order.total_amount,
      items: order.items.map((item) => ({
        key: item.product_id,
        name: item.product_name_snapshot,
        qty: item.quantity,
        total: Math.round(item.list_price_snapshot * (100 - item.discount_rate_snapshot) / 1000)
          * 10 * item.quantity,
      })),
    }
    paymentStep.value = order.status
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
        <h2>{{ paymentStep === 'cart' ? '장바구니' : '테스트 결제' }}</h2>
        <button class="icon-btn" type="button" aria-label="닫기" @click="close">
          <AppIcon name="close" boxed />
        </button>
      </header>
      <div v-if="payment" class="drawer__body payment">
        <h3 v-if="paymentStep === 'confirm'">결제 내용을 확인해 주세요</h3>
        <h3 v-else-if="paymentStep === 'paid'" role="status">테스트 결제가 완료됐어요.</h3>
        <h3 v-else role="status">테스트 결제가 취소·환불되었습니다.</h3>
        <ul class="payment__items" aria-label="결제 상품">
          <li v-for="item in payment.items" :key="item.key" class="citem">
            <div class="citem__info">
              <p class="citem__name">{{ item.name }}</p>
              <p>수량 {{ item.qty }}개 · {{ formatNumber(item.total) }}원</p>
            </div>
          </li>
        </ul>
        <p>결제 금액 <strong>{{ formatNumber(payment.total) }}원</strong></p>
        <p v-if="paymentStep === 'confirm'">실제 청구 없이 결제 흐름을 체험할 수 있어요.</p>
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
          <button class="btn-order" type="button" :disabled="isPaymentPending" @click="submitPayment">테스트 결제하기</button>
          <button class="btn-login" type="button" :disabled="isPaymentPending" @click="resetPayment">장바구니로 돌아가기</button>
        </template>
        <template v-else>
          <button v-if="paymentStep === 'paid'" class="btn-order" type="button" :disabled="isPaymentPending" @click="submitPayment">
            취소·환불
          </button>
          <button class="btn-login" type="button" @click="close">닫기</button>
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
.payment { padding-top: 18px; }
.payment__items { list-style: none; margin: 12px 0; padding: 0; }
.payment__actions { display: grid; gap: 8px; }
</style>
