<script setup>
import ProductPrice from './ProductPrice.vue'
import ProductThumb from './ProductThumb.vue'

defineProps({ product: { type: Object, required: true } })
</script>

<template>
  <div class="pmini">
    <span class="pmini__thumb"><ProductThumb :product="product" :size="120" /></span>
    <div class="pmini__info">
      <p class="pmini__name">{{ product.name }}</p>
      <p class="pmini__price">
        <strong v-if="(product.stock ?? product.stock_qty) === 0">판매종료</strong>
        <ProductPrice v-else :product="product" :show-original="false" />
      </p>
    </div>
  </div>
</template>

<style scoped>
.pmini__price :deep(.price em) { font-size: 0.8em; }
</style>
