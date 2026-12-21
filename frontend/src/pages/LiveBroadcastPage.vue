<script setup>
import { computed } from 'vue'
import LiveShopView from '../features/live/components/LiveShopView.vue'
import { broadcasts } from '../features/live/data/broadcasts'
import LiveOnPage from './LiveOnPage.vue'

const props = defineProps({ id: { type: String, required: true } })
const catalogBroadcast = computed(() => broadcasts.find((broadcast) => broadcast.routeId === props.id))
</script>

<template>
  <LiveShopView v-if="catalogBroadcast" :broadcast-key="catalogBroadcast.id" />
  <LiveOnPage v-else :broadcast-id="id" />
</template>
