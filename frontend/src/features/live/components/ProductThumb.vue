<script setup>
import { ref } from 'vue'
import { imageUrl } from '../../../shared/format'

defineProps({
  product: { type: Object, required: true },
  size: { type: Number, default: 160 },
})
const hasError = ref(false)
</script>

<template>
  <img
    v-if="product.img && !hasError"
    class="pimg"
    :src="imageUrl(product.img, size, size)"
    alt=""
    loading="lazy"
    decoding="async"
    @error="hasError = true"
  />
  <template v-else>{{ product.emoji || '🛍️' }}</template>
</template>
