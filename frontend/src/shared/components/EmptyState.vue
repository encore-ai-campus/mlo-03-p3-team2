<script setup>
defineProps({
  icon: { type: String, required: true },
  title: { type: String, required: true },
  description: { type: String, required: true },
})
</script>

<template>
  <div class="empty">
    <div class="empty__icon">{{ icon }}</div>
    <p>{{ title }}</p>
    <span>{{ description }}</span>
  </div>
</template>
