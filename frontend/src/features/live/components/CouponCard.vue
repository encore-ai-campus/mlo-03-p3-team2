<script setup>
import { useShop } from '../hooks/useShop'
import CouponButton from './CouponButton.vue'

defineProps({ coupon: { type: Object, required: true } })
const { coupons } = useShop()
</script>

<template>
  <div
    class="coupon"
    :class="{ 'is-owned': coupons.has(coupon.id) }"
    :style="{ '--c1': coupon.theme[0], '--c2': coupon.theme[1] }"
  >
    <p class="coupon__title">{{ coupon.title }}</p>
    <p class="coupon__amount">{{ coupon.amount }}</p>
    <p class="coupon__desc">{{ coupon.desc }}</p>
    <CouponButton :coupon-id="coupon.id" label="쿠폰 받기" />
  </div>
</template>
