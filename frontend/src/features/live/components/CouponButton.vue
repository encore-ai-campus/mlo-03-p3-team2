<script setup>
import { computed } from 'vue'
import AppIcon from '../../../shared/components/AppIcon.vue'
import { useShop } from '../hooks/useShop'

const props = defineProps({
  couponId: { type: String, required: true },
  label: { type: String, required: true },
})
const { coupons, claimCoupon } = useShop()
const isOwned = computed(() => coupons.has(props.couponId))
</script>

<template>
  <button class="coupon__btn" type="button" @click="claimCoupon(couponId)">
    <AppIcon :name="isOwned ? 'check' : 'download'" />{{ isOwned ? '받기 완료' : label }}
  </button>
</template>
