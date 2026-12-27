<script setup>
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import AppIcon from '../../../shared/components/AppIcon.vue'
import EmptyState from '../../../shared/components/EmptyState.vue'
import { formatNumber } from '../../../shared/format'
import { useBodyClass } from '../../../shared/hooks/useBodyClass'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { useToast } from '../../../shared/hooks/useToast'
import { useShop } from '../hooks/useShop'
import ProductThumb from './ProductThumb.vue'

const route = useRoute()
const { showToast } = useToast()
const {
  cartRows, cartTotal, isCartOpen, changeQuantity, removeFromCart,
  memberCart, memberRows, isMemberCart, isCartLoading, cartError, openMemberCart,
} = useShop()
const rows = computed(() => isMemberCart.value ? memberRows.value : cartRows.value)

const close = () => { isCartOpen.value = false }
const checkout = () => showToast('데모 버전이라 실제 결제는 진행되지 않아요 🙂')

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
        <div v-if="isMemberCart && cartError" role="alert">
          <p>{{ cartError }}</p>
          <button type="button" @click="openMemberCart">다시 조회</button>
        </div>
        <EmptyState
          v-if="!rows.length && (!isMemberCart || (!isCartLoading && !cartError))"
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
            <p v-if="isMemberCart">수량 {{ row.qty }}개</p>
            <div v-else class="qty">
              <button type="button" aria-label="수량 빼기" @click="changeQuantity(row.key, -1)">
                −
              </button>
              <span>{{ row.qty }}</span>
              <button type="button" aria-label="수량 더하기" @click="changeQuantity(row.key, 1)">
                +
              </button>
            </div>
          </div>
          <button
            v-if="!isMemberCart"
            class="citem__del"
            type="button"
            aria-label="삭제"
            @click="removeFromCart(row.key)"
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
      </footer>
      <footer v-else-if="!isMemberCart && cartRows.length" class="drawer__foot">
        <dl class="sum">
          <div><dt>총 상품 금액</dt><dd>{{ cartTotal }}원</dd></div>
        </dl>
        <button class="btn-order" type="button" @click="checkout">
          {{ cartTotal }}원 주문하기
        </button>
      </footer>
    </aside>
  </div>
</template>
