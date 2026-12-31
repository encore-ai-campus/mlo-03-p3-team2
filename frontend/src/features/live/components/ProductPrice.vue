<script setup>
import { computed } from 'vue'
import { formatNumber } from '../../../shared/format'
import { priceInfo } from '../data/productPrice'

const props = defineProps({
  product: { type: Object, required: true },
  showOriginal: { type: Boolean, default: true }, // 좁은 자리에서는 정가를 뺀다.
})
const info = computed(() => priceInfo(props.product))
</script>

<template>
  <span class="price">
    <em v-if="info.rate"><span class="price__label">할인율 </span>{{ info.rate }}%</em>
    <b>{{ formatNumber(info.price) }}원</b>
    <del v-if="info.original && showOriginal"><span class="price__label">정가 </span>{{ formatNumber(info.original) }}원</del>
  </span>
</template>

<style scoped>
.price { position: relative; display: inline-flex; flex-wrap: wrap; align-items: baseline; gap: 0 4px; white-space: nowrap; }
.price em { color: var(--brand-strong); font-size: .8em; font-style: normal; font-weight: 800; }
.price b { font-weight: 800; }
.price del { color: var(--text-muted); font-size: 12px; font-weight: 400; }
.price__label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
</style>
