<script setup>
import AppIcon from '../../../shared/components/AppIcon.vue'
import { formatCompact } from '../../../shared/format'

defineProps({ viewers: { type: Number, required: true } })
</script>

<template>
  <span class="badge-dim"><AppIcon name="eye" /><b>{{ formatCompact(viewers) }}</b></span>
</template>
