<script setup>
import { ref } from 'vue'
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'
import LiveStream from './LiveStream.vue'
import LoopStream from './LoopStream.vue'

defineProps({ item: { type: Object, required: true } })
const isBuffering = ref(false)
</script>

<template>
  <LoopStream v-if="item.loopVideo" :src="item.loopVideo" is-preview @change="isBuffering = $event.isBuffering" />
  <LiveStream v-else-if="item.isStudio" :route-key="item.routeId" is-preview @change="isBuffering = $event.isBuffering" />
  <LoadingSpinner v-if="isBuffering" is-delayed />
</template>
