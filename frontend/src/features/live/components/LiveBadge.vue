<script setup>
import { formatNumber } from '../../../shared/format'

defineProps({ viewers: { type: Number, required: true } })
</script>

<template>
  <span class="live-badge">
    <span class="badge-live">LIVE</span>
    <span class="badge-dim">{{ formatNumber(viewers) }} 시청</span>
  </span>
</template>
