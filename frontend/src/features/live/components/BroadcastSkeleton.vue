<script setup>
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'

defineProps({ type: { type: String, required: true } })
</script>

<template>
  <span class="loading-status" role="status">불러오는 중</span>
  <div
    v-for="n in (type === 'clip' ? 7 : 5)"
    :key="n"
    class="card card--skeleton"
    :class="`card--${type}`"
    aria-hidden="true"
  >
    <div class="card__thumb skeleton-box"><LoadingSpinner /></div>
    <div class="card__body">
      <div class="card__title">
        <div class="skeleton-line skeleton-line--title" />
        <div v-if="type !== 'clip'" class="skeleton-line skeleton-line--sub" />
      </div>
      <div v-if="type === 'live'" class="pmini skeleton-box" />
      <div v-else class="card__sub skeleton-line skeleton-line--ch" />
    </div>
  </div>
</template>
