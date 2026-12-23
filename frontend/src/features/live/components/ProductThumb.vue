<script setup>
import { ref } from 'vue'
import { imageUrl } from '../../../shared/format'

defineProps({
  product: { type: Object, required: true },
  size: { type: Number, default: 160 },
  alt: { type: String, default: '' },
  loading: { type: String, default: 'lazy' },
})
const hasError = ref(false)
</script>

<template>
  <img
    v-if="product.img && !hasError"
    class="pimg"
    :src="imageUrl(product.img, size, size)"
    :alt="alt"
    :loading="loading"
    decoding="async"
    @error="hasError = true"
  />
  <slot v-else>{{ product.emoji || '🛍️' }}</slot>
</template>
