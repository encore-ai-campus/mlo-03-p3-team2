<script setup>
import { formatNumber } from '../../../shared/format'
import { productDemoImage } from '../data/productImages'

defineProps({
  products: { type: Object, required: true },
  idleMessage: { type: String, default: '' },
})
</script>

<template>
  <div class="db-product-grid" aria-live="polite">
    <p v-if="products.status === 'loading'" class="db-product-state">상품을 불러오는 중이에요.</p>
    <p v-else-if="products.status === 'error'" class="db-product-state">{{ products.error }}</p>
    <p v-else-if="products.status === 'idle'" class="db-product-state">{{ idleMessage }}</p>
    <p v-else-if="!products.items.length" class="db-product-state">조건에 맞는 상품이 없어요.</p>
    <article v-for="product in products.items" :key="product.id" class="db-product-card">
      <div class="db-product-card__media">
        <img
          class="db-product-card__image"
          :src="productDemoImage(product.product_key)"
          :alt="`${product.name} 예시 이미지`"
          loading="lazy"
          decoding="async"
        />
        <span class="db-product-card__image-badge">데모 이미지</span>
      </div>
      <span class="db-product-card__label">Enshora 상품</span>
      <h3><RouterLink :to="`/products/${product.id}`">{{ product.name }}</RouterLink></h3>
      <p class="db-product-card__price">{{ formatNumber(product.price) }}원</p>
      <p class="db-product-card__meta">
        상품 {{ product.product_key }} · 방송 {{ product.broadcast_key }}
      </p>
    </article>
  </div>
</template>
