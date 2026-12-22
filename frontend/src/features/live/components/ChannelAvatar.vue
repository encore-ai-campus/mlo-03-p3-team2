<script setup>
defineProps({
  channel: { type: Object, required: true },
  large: Boolean,
})
</script>

<template>
  <span class="avatar" :class="{ 'avatar--lg': large }" :style="{ '--ac': channel.color }">
    {{ channel.avatar }}
  </span>
</template>
