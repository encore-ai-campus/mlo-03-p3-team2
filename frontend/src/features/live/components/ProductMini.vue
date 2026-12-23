<script setup>
import { formatNumber } from '../../../shared/format'
import { salePrice } from '../data/cart'
import ProductThumb from './ProductThumb.vue'

defineProps({ product: { type: Object, required: true } })
</script>

<template>
  <div class="pmini">
    <span class="pmini__thumb"><ProductThumb :product="product" :size="120" /></span>
    <div class="pmini__info">
      <p class="pmini__name">{{ product.name }}</p>
      <p class="pmini__price">
        <em v-if="product.discount">{{ product.discount }}%</em><b>{{ formatNumber(salePrice(product)) }}원</b>
      </p>
    </div>
  </div>
</template>
