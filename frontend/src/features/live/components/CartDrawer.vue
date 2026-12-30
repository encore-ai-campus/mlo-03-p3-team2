<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import AppIcon from '../../../shared/components/AppIcon.vue'
import EmptyState from '../../../shared/components/EmptyState.vue'
import { formatNumber } from '../../../shared/format'
import { useBodyClass } from '../../../shared/hooks/useBodyClass'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { useShop } from '../hooks/useShop'
import ProductThumb from './ProductThumb.vue'

const route = useRoute()
const {
  isCartOpen,
  memberCart, memberRows, isCartLoading, isCartMutating, cartError, openMemberCart,
  changeMemberQuantity, removeMemberItem,
} = useShop()
const memberActionsDisabled = computed(() => (
  isCartLoading.value || isCartMutating.value || Boolean(cartError.value)
))

const paymentStep = ref('cart')
const payment = ref(null)
const stepTitle = ref(null)
const headers = {
  cart: '장바구니', confirm: '결제하기', processing: '결제하기',
  paid: '결제 완료', cancelConfirm: '주문 취소', refunded: '취소·환불 완료',
}
const messages = {
  confirm: '결제 내용을 확인해 주세요',
  processing: '결제를 처리하고 있어요.',
  paid: '결제가 완료되었습니다',
  cancelConfirm: '주문을 취소할까요? 취소하면 바로 환불 처리돼요.',
  refunded: '취소·환불이 완료되었습니다',
}
const timeFormat = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short' })

// 처리 단계를 벗어나거나 컴포넌트가 사라지면 Vue가 타이머를 정리한다.
watch(paymentStep, (step, previous, onCleanup) => {
  if (isCartOpen.value) stepTitle.value?.focus()
  if (step !== 'processing') return

  const timer = setTimeout(() => {
    if (!isCartOpen.value || paymentStep.value !== 'processing') return
    payment.value.paidAt = new Date()
    paymentStep.value = 'paid'
  }, 800)
  onCleanup(() => clearTimeout(timer))
}, { flush: 'post' })

function refund() {
  payment.value.refundedAt = new Date()
  paymentStep.value = 'refunded'
}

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
    total: memberCart.value.total_amount,
    items: memberRows.value.map(({ key, product, qty, total }) => ({
      key, name: product.name, qty, total,
    })),
  }
  paymentStep.value = 'confirm'
}

useBodyClass('no-scroll', isCartOpen)
useBodyClass('cart-open', isCartOpen)
useEventListener(() => document, 'keydown', (event) => {
  if (event.key !== 'Escape' || !isCartOpen.value) return
  event.preventDefault() // 플레이어까지 함께 닫히지 않게 한다.
  close()
})
watch(() => route.path, close)
watch(() => route.fullPath, () => { if (payment.value) close() })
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
          <h3>{{ messages[paymentStep] }}</h3>
        </div>
        <span v-if="paymentStep === 'paid'" class="payment__badge">배송 준비 중</span>
        <span v-if="paymentStep === 'refunded'" class="payment__badge">취소·환불 완료</span>
        <p v-if="payment.paidAt">
          결제 시각 <time :datetime="payment.paidAt.toISOString()">{{ timeFormat.format(payment.paidAt) }}</time>
        </p>
        <p v-if="payment.refundedAt">
          취소·환불 시각 <time :datetime="payment.refundedAt.toISOString()">{{ timeFormat.format(payment.refundedAt) }}</time>
        </p>
        <p class="payment__notice">테스트 결제예요. 실제로 청구되지 않고 장바구니와 주문 내역에도 반영되지 않아요.</p>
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
        <template v-if="paymentStep === 'confirm' || paymentStep === 'processing'">
          <button class="btn-order" type="button" :disabled="paymentStep === 'processing'" @click="paymentStep = 'processing'">
            {{ formatNumber(payment.total) }}원 결제하기
          </button>
          <button class="btn-login" type="button" :disabled="paymentStep === 'processing'" @click="resetPayment">
            장바구니로 돌아가기
          </button>
        </template>
        <template v-else-if="paymentStep === 'cancelConfirm'">
          <button class="btn-order" type="button" @click="refund">주문 취소하기</button>
          <button class="btn-login" type="button" @click="paymentStep = 'paid'">돌아가기</button>
        </template>
        <template v-else>
          <button class="btn-order" type="button" @click="close">
            {{ route.path.startsWith('/live/') ? '계속 시청하기' : '계속 쇼핑하기' }}
          </button>
          <button v-if="paymentStep === 'paid'" class="btn-login" type="button" @click="paymentStep = 'cancelConfirm'">
            주문 취소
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
.payment { padding-top: 18px; }
.payment__badge { display: inline-block; margin: 8px 0; padding: 4px 10px; border-radius: var(--radius); background: var(--bg-soft); font-weight: 700; }
.payment__notice { margin-top: 12px; padding-left: 10px; border-left: 3px solid var(--brand); color: var(--text-2); font-size: 13px; }
.payment__items { list-style: none; margin: 12px 0; padding: 0; }
.payment__actions { display: grid; gap: 8px; }
.payment__actions .btn-order { margin-top: 0; }
.payment__actions .btn-login { margin-left: 0; width: 100%; height: 44px; }
</style>
