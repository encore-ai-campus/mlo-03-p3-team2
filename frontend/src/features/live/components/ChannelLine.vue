<script setup>
import ChannelAvatar from './ChannelAvatar.vue'

defineProps({ channel: { type: Object, required: true } })
</script>

<template>
  <p class="card__ch"><ChannelAvatar :channel="channel" /><span>{{ channel.name }}</span></p>
</template>
