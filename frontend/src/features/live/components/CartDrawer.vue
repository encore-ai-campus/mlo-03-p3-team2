<script setup>
import { watch } from 'vue'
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
const { cartRows, cartSummary, isCartOpen, changeQuantity, removeFromCart } = useShop()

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
        <EmptyState
          v-if="!cartRows.length"
          icon="🛍️"
          title="장바구니가 비어 있어요"
          description="라이브에서 마음에 드는 상품을 담아보세요"
        />
        <div v-for="row in cartRows" :key="row.key" class="citem">
          <span class="citem__thumb"><ProductThumb :product="row.product" /></span>
          <div class="citem__info">
            <p class="citem__ch">{{ row.channel.name }}</p>
            <p class="citem__name">{{ row.product.name }}</p>
            <p class="citem__price">
              <em v-if="row.product.discount">{{ row.product.discount }}%</em><b>{{ formatNumber(row.total) }}원</b>
            </p>
            <div class="qty">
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
            class="citem__del"
            type="button"
            aria-label="삭제"
            @click="removeFromCart(row.key)"
          >
            <AppIcon name="close" />
          </button>
        </div>
      </div>
      <footer v-if="cartRows.length" class="drawer__foot">
        <dl class="sum">
          <div><dt>상품금액</dt><dd>{{ cartSummary.subtotal }}원</dd></div>
          <div>
            <dt>
              쿠폰할인<small v-if="cartSummary.couponName">{{ cartSummary.couponName }}</small>
            </dt>
            <dd class="minus">-{{ cartSummary.discount }}원</dd>
          </div>
          <div><dt>배송비</dt><dd>무료</dd></div>
          <div class="sum__total"><dt>결제예정금액</dt><dd>{{ cartSummary.total }}원</dd></div>
        </dl>
        <button class="btn-order" type="button" @click="checkout">
          {{ cartSummary.total }}원 주문하기
        </button>
      </footer>
    </aside>
  </div>
</template>
