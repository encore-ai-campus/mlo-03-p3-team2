<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { formatCountdown } from '../../../shared/format'
import AlarmButton from './AlarmButton.vue'

const props = defineProps({ item: { type: Object, required: true } })
const now = ref(Date.now())
const remaining = computed(() => formatCountdown(props.item.startAt - now.value))
let timer

onMounted(() => { timer = setInterval(() => { now.value = Date.now() }, 1000) })
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <div class="stage__countdown">
    <p>방송 시작까지</p>
    <strong>{{ remaining }}</strong>
    <AlarmButton class="btn-alarm--light" :item="item" />
  </div>
</template>
