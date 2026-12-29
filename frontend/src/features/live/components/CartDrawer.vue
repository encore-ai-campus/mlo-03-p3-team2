<script setup>
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../../../shared/components/AppIcon.vue'
import EmptyState from '../../../shared/components/EmptyState.vue'
import { formatNumber } from '../../../shared/format'
import { useBodyClass } from '../../../shared/hooks/useBodyClass'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { useToast } from '../../../shared/hooks/useToast'
import { useShop } from '../hooks/useShop'
import ProductThumb from './ProductThumb.vue'

const route = useRoute()
const router = useRouter()
const { showToast } = useToast()
const {
  cartRows, cartTotal, isCartOpen, changeQuantity, removeFromCart,
  memberCart, memberRows, isMemberCart, isCartLoading, isCartMutating, cartError, openMemberCart,
  changeMemberQuantity, removeMemberItem,
  checkoutMemberCart, orderReceipt, orderError,
} = useShop()
const rows = computed(() => isMemberCart.value ? memberRows.value : cartRows.value)
const memberActionsDisabled = computed(() => isMemberCart.value
  && (isCartLoading.value || isCartMutating.value || Boolean(cartError.value)))

function adjustQuantity(key, delta) {
  if (isMemberCart.value) changeMemberQuantity(key, delta)
  else changeQuantity(key, delta)
}

function removeItem(key) {
  if (isMemberCart.value) removeMemberItem(key)
  else removeFromCart(key)
}

const close = () => { isCartOpen.value = false }
const checkoutDemo = () => showToast('데모 버전이라 실제 결제는 진행되지 않아요 🙂')

async function checkout() {
  const returnTo = route.fullPath
  const result = await checkoutMemberCart()
  if (result === 'login' && route.fullPath === returnTo) {
    await router.push({ path: '/login', query: { returnTo, cart: '1' } })
  }
}

useBodyClass('no-scroll', isCartOpen)
useEventListener(() => document, 'keydown', (event) => {
  if (event.key !== 'Escape' || !isCartOpen.value) return
  event.preventDefault() // 플레이어까지 함께 닫히지 않게 한다.
  close()
})
watch(() => route.path, close)
</script>

<template>
  <div class="drawer" :class="{ 'is-open': isCartOpen }" :aria-hidden="!isCartOpen">
    <div class="drawer__dim" @click="close" />
    <aside class="drawer__panel" role="dialog" aria-label="장바구니">
      <header class="drawer__head">
        <h2>장바구니</h2>
        <button class="icon-btn" type="button" aria-label="닫기" @click="close">
          <AppIcon name="close" boxed />
        </button>
      </header>
      <div class="drawer__body">
        <p v-if="isMemberCart && isCartLoading" role="status">장바구니를 불러오는 중이에요.</p>
        <p v-if="isMemberCart && isCartMutating" role="status">요청을 처리하는 중이에요.</p>
        <div v-if="isMemberCart && cartError" role="alert">
          <p>{{ cartError }}</p>
          <button type="button" @click="openMemberCart">다시 조회</button>
        </div>
        <div v-if="isMemberCart && orderReceipt" role="status">
          <p>주문이 접수됐어요.</p>
          <p>주문번호 {{ orderReceipt.order_number }}</p>
          <p>최종 금액 {{ formatNumber(orderReceipt.total_amount) }}원</p>
          <RouterLink class="btn-login" to="/orders" @click="close">주문 내역 보기</RouterLink>
        </div>
        <div v-if="isMemberCart && orderError" role="alert">
          <p>{{ orderError }}</p>
          <RouterLink class="btn-login" to="/orders" @click="close">주문 내역 보기</RouterLink>
        </div>
        <EmptyState
          v-if="!rows.length && !memberActionsDisabled && (!isMemberCart || !orderReceipt)"
          icon="🛍️"
          title="장바구니가 비어 있어요"
          description="라이브에서 마음에 드는 상품을 담아보세요"
        />
        <div v-for="row in rows" :key="row.key" class="citem">
          <span class="citem__thumb"><ProductThumb :product="row.product" /></span>
          <div class="citem__info">
            <p class="citem__ch">{{ row.channel.name }}</p>
            <p class="citem__name">{{ row.product.name }}</p>
            <p class="citem__price">
              <b>{{ formatNumber(row.total) }}원</b>
            </p>
            <div class="qty">
              <button
                type="button"
                aria-label="수량 빼기"
                :disabled="memberActionsDisabled || (isMemberCart && row.qty <= 1)"
                @click="adjustQuantity(row.key, -1)"
              >
                −
              </button>
              <span>{{ row.qty }}</span>
              <button
                type="button"
                aria-label="수량 더하기"
                :disabled="memberActionsDisabled || (isMemberCart && row.qty >= 99)"
                @click="adjustQuantity(row.key, 1)"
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
            @click="removeItem(row.key)"
          >
            <AppIcon name="close" />
          </button>
        </div>
      </div>
      <footer v-if="isMemberCart && memberCart?.items.length" class="drawer__foot">
        <dl class="sum">
          <div><dt>상품 금액</dt><dd>{{ formatNumber(memberCart.subtotal) }}원</dd></div>
          <div><dt>배송비</dt><dd>{{ formatNumber(memberCart.shipping_fee) }}원</dd></div>
          <div><dt>합계</dt><dd>{{ formatNumber(memberCart.total_amount) }}원</dd></div>
        </dl>
        <button class="btn-order" type="button" :disabled="memberActionsDisabled" @click="checkout">
          {{ formatNumber(memberCart.total_amount) }}원 주문하기
        </button>
      </footer>
      <footer v-else-if="!isMemberCart && cartRows.length" class="drawer__foot">
        <dl class="sum">
          <div><dt>총 상품 금액</dt><dd>{{ cartTotal }}원</dd></div>
        </dl>
        <button class="btn-order" type="button" @click="checkoutDemo">
          {{ cartTotal }}원 주문하기
        </button>
      </footer>
    </aside>
  </div>
</template>

<style scoped>
.btn-order:disabled { opacity: .55; cursor: default; }
</style>
