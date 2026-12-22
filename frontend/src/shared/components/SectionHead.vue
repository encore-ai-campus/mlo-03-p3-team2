<script setup>
defineProps({
  title: { type: String, required: true },
  description: { type: String, default: '' },
})
</script>

<template>
  <div class="section__head">
    <div>
      <h2>{{ title }}<slot /></h2>
      <p v-if="description">{{ description }}</p>
    </div>
  </div>
</template>
