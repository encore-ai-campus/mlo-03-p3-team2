<script setup>
import LiveStream from './LiveStream.vue'
import LoopStream from './LoopStream.vue'

defineProps({ item: { type: Object, required: true } })
</script>

<template>
  <LoopStream v-if="item.loopVideo" :src="item.loopVideo" is-preview />
  <LiveStream v-else-if="item.isStudio" :route-key="item.routeId" is-preview />
</template>
