<script setup>
import { computed } from 'vue'
import AppIcon from '../../../shared/components/AppIcon.vue'
import { useShop } from '../hooks/useShop'

const props = defineProps({ item: { type: Object, required: true } })
const { alarms, toggleAlarm } = useShop()
const isOn = computed(() => alarms.has(props.item.id))
</script>

<template>
  <button
    class="btn-alarm"
    :class="{ 'is-on': isOn }"
    type="button"
    :aria-pressed="isOn"
    @click="toggleAlarm(item)"
  >
    <AppIcon name="bell" /><span>{{ isOn ? '알림 신청 완료' : '알림받기' }}</span>
  </button>
</template>
