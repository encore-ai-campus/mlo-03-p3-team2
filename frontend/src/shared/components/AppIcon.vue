<script setup>
import { computed } from 'vue'
import { ICONS } from '../icons'

// boxed는 기존 스타일의 [data-icon] 크기 규칙을 사용할 때 켠다.
const props = defineProps({
  name: { type: String, required: true },
  boxed: Boolean,
})
const icon = computed(() => ICONS[props.name])
const svgAttrs = computed(() => (icon.value.isFilled
  ? { fill: 'currentColor' }
  : {
      fill: 'none',
      stroke: 'currentColor',
      'stroke-width': icon.value.strokeWidth ?? 2,
      'stroke-linecap': 'round',
      'stroke-linejoin': 'round',
    }))
</script>

<template>
  <i v-if="boxed" :data-icon="name">
    <svg viewBox="0 0 24 24" aria-hidden="true" v-bind="svgAttrs" v-html="icon.body" />
  </i>
  <svg v-else viewBox="0 0 24 24" aria-hidden="true" v-bind="svgAttrs" v-html="icon.body" />
</template>
