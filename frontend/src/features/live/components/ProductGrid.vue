<script setup>
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'
import { categories } from '../data/broadcastCatalog'
import ProductPrice from './ProductPrice.vue'
import ProductThumb from './ProductThumb.vue'

defineProps({
  products: { type: Object, required: true },
  idleMessage: { type: String, default: '' },
  liveIds: { type: Set, default: () => new Set() }, // 지금 방송 중인 상품
})

const categoryOf = (product) => categories.find(({ id }) => id === product.category_id)?.name
</script>

<template>
  <div class="db-product-grid" aria-live="polite">
    <template v-if="products.status === 'loading'">
      <span class="loading-status">상품을 불러오는 중이에요.</span>
      <div v-for="n in 10" :key="n" class="db-product-card" aria-hidden="true">
        <div class="db-product-card__media skeleton-box"><LoadingSpinner /></div>
        <span class="db-product-card__label skeleton-line" />
        <h3><span class="skeleton-line skeleton-line--title" /></h3>
        <p class="db-product-card__price skeleton-line">&nbsp;</p>
      </div>
    </template>
    <p v-else-if="products.status === 'error'" class="db-product-state">{{ products.error }}</p>
    <p v-else-if="products.status === 'idle'" class="db-product-state">{{ idleMessage }}</p>
    <p v-else-if="!products.items.length" class="db-product-state">조건에 맞는 상품이 없어요.</p>
    <RouterLink
      v-for="product in products.items"
      :key="product.id"
      :to="`/products/${product.id}`"
      class="db-product-card"
    >
      <div class="db-product-card__media">
        <ProductThumb :product="product" :alt="`${product.name} 대표 이미지`">
          <span class="product-fallback" aria-hidden="true">Enshora</span>
        </ProductThumb>
        <span v-if="liveIds.has(product.id)" class="badge-live">LIVE</span>
      </div>
      <span class="db-product-card__label">{{ categoryOf(product) }}</span>
      <h3>{{ product.name }}</h3>
      <p class="db-product-card__price"><ProductPrice :product="product" /></p>
    </RouterLink>
  </div>
</template>
