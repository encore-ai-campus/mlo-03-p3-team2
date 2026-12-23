<script setup>
import { computed, reactive } from 'vue'
import { imageUrl } from '../../../shared/format'

const props = defineProps({
  product: { type: Object, required: true },
  size: { type: Number, default: 160 },
  alt: { type: String, default: '' },
  loading: { type: String, default: 'lazy' },
})

// 원 상품 이미지(image_url), 목업 이미지(img) 순으로 쓰고 불러오지 못한 주소는 건너뛴다.
const failedSources = reactive(new Set())
const source = computed(() => (
  [props.product.image_url, props.product.img].find((value) => value && !failedSources.has(value))
))
</script>

<template>
  <img
    v-if="source"
    :key="source"
    class="pimg"
    :src="imageUrl(source, size, size)"
    :alt="alt"
    :loading="loading"
    decoding="async"
    @error="failedSources.add(source)"
  />
  <slot v-else>{{ product.emoji || '🛍️' }}</slot>
</template>
